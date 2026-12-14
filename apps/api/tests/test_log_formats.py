"""Verify physical locations and byte preservation across supported non-CSV logs."""

import csv
import io
import struct
from hashlib import sha256

import pytest
from tensorboard.compat.proto import event_pb2, summary_pb2, tensor_pb2
from tensorboard.compat.tensorflow_stub.pywrap_tensorflow import masked_crc32c

from .helpers import upload


def event(step: int, tag: str, value: float, tensor=False) -> bytes:
    scalar = summary_pb2.Summary.Value(tag=tag)
    if tensor:
        scalar.tensor.CopyFrom(
            tensor_pb2.TensorProto(dtype=1, tensor_content=struct.pack("<f", value))
        )
    else:
        scalar.simple_value = value
    payload = event_pb2.Event(
        step=step, summary=summary_pb2.Summary(value=[scalar])
    ).SerializeToString()
    size = struct.pack("<Q", len(payload))
    return (
        size
        + struct.pack("<I", masked_crc32c(size))
        + payload
        + struct.pack("<I", masked_crc32c(payload))
    )


def test_jsonl_fields(client):
    data = (
        b'\xef\xbb\xbf\n{"step": 3, "metrics":{"acc":1.200e-2}, "stage":"train"}\n'
        b'{"metrics":{"acc":null}, "step":0}\n{"step":6,"loss":0}\n'
    )
    response = upload(client, data, filename="train.jsonl")
    assert response.status_code == 201, response.text
    run = response.json()
    assert run["metrics"] == ["metrics.acc", "loss"]
    assert run["sha256"] == sha256(data).hexdigest()
    path = "/api/runs/" + str(run["id"])
    assert client.get(path + "/original").content == data
    assert client.get(path).json()["rows"][0]["epoch"] == 0
    source = client.get(path + "/source?epoch=3&metric=metrics.acc").json()
    assert (source["line"], source["column"], source["raw_value"]) == (2, 2, "1.200e-2")
    assert source["value"] == 0.012 and source["raw_row"].startswith('{"step": 3')
    absent = client.get(path + "/source?epoch=6&metric=metrics.acc").json()
    assert absent["column"] is None and absent["value"] is None
    export = client.get("/api/export.csv", params={"run_id": run["id"], "metric": "metrics.acc"})
    reader = csv.DictReader(io.StringIO(export.content.decode("utf-8-sig")))
    assert [(r["line"], r["column"]) for r in reader] == [("3", "1"), ("2", "2"), ("4", "")]


def test_tensorboard_sparse_scalars(client):
    data = event(0, "loss", 0) + event(0, "map", 0.75, True) + event(4, "loss", 0.5)
    response = upload(client, data, filename="events.out.tfevents.mock")
    assert response.status_code == 201, response.text
    run = response.json()
    assert run["metrics"] == ["loss", "map"]
    path = "/api/runs/" + str(run["id"])
    assert client.get(path + "/original").content == data
    assert client.get(path).json()["rows"][1]["values"] == {"loss": 0.5, "map": None}
    source = client.get(path + "/source?epoch=0&metric=map").json()
    assert (source["line"], source["column"], source["value"]) == (2, 1, 0.75)
    assert source["sha256"] == sha256(data).hexdigest()
    assert client.get(path + "/source?epoch=4&metric=map").json()["line"] is None
    export = client.get("/api/export.csv", params={"run_id": run["id"], "metric": "map"})
    reader = csv.DictReader(io.StringIO(export.content.decode("utf-8-sig")))
    assert [(r["line"], r["column"]) for r in reader] == [("2", "1"), ("", "")]


@pytest.mark.parametrize(
    ("name", "data"),
    [
        ("train.jsonl", b'{"step":0,"score":1,"score":2}'),
        ("train.jsonl", b'{"score":0}'),
        ("train.jsonl", b'{"step":0,"x":0}\n{"step":0,"x":2}'),
        ("train.jsonl", b'{"step":0,"x":0}\n{"step":2,"x":"bad"}'),
        ("train.jsonl", b'{"step":0,"x":1e-999}'),
        ("train.jsonl", b'{"step":0,"a.b":0,"a":{"b":0}}'),
        ("events.out.tfevents.demo", event(0, "x", 1)[:-1]),
        ("events.out.tfevents.demo", event(0, "x", 1) + event(0, "x", 2)),
        ("events.out.tfevents.demo", event(0, "x", 1)[:-4] + b"\x00" * 4),
    ],
)
def test_invalid_log_is_atomic(client, name, data):
    result = upload(client, data, filename=name)
    assert result.status_code == 422, result.text
    assert client.get("/api/runs").json() == []
