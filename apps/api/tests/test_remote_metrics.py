"""A running CSV can grow, rotate or disappear independently of committed experiments."""

import json
import stat
from base64 import b64decode
from hashlib import sha256

import pytest

from researchflow.middleware import MAX_CSV_BYTES
from researchflow.remote import metric_probe

from .remote_loopback import Peer
from .remote_metric_peer import MetricCommands
from .test_remote_loopback import JOBS, submit

PATH = "runs/results.csv"
CSV = b"epoch,loss,time\r\n0,0.5,0\r\n"


@pytest.fixture
def job(client, tmp_path, monkeypatch):
    root = tmp_path / "work"
    root.mkdir()
    peer = Peer(root, "/work", MetricCommands())
    client.portal.call(peer.listen)
    try:
        peer.register(client, monkeypatch)
        task = submit(client).json()
        yield peer, JOBS + "/" + task["id"]
    finally:
        client.portal.call(peer.close)


def read(client, url, previous=None):
    body = {"path": PATH}
    if previous:
        body.update({key: previous[key] for key in ("cursor", "file_id", "stamp")})
    response = client.post(url + "/metrics", json=body)
    assert response.status_code == 200, response.text
    return response.json()


def save(client, url, receipt, data, path=PATH):
    config = dict(path=path, receipt=receipt, seed=0, dataset="synthetic", evaluation="holdout")
    return client.post(
        url + "/snapshot",
        data={"config": json.dumps(config)},
        files={"file": ("results.csv", data)},
    )


def test_resume_and_archive_prior_version_while_disconnected(client, job):
    peer, url = job
    remote = peer.process.linux
    assert read(client, url)["status"] == "missing"
    remote.file = CSV + b'1,"\n'
    first = read(client, url)
    assert first["receipt"]["length"] == len(CSV)
    assert b64decode(first["block"]) == remote.file
    assert read(client, url, first)["block"] == ""
    client.portal.call(peer.close)
    assert client.post(url + "/metrics", json={"path": PATH}).status_code == 502
    assert client.get(JOBS).json()[0]["state"] == "unknown"
    client.portal.call(peer.listen)
    remote.file += b'0.4",1\r\n2,,3\r\n'
    second = read(client, url, first)
    assert b64decode(second["block"]) == b'0.4",1\r\n2,,3\r\n'
    observed = remote.file
    assert second["job"]["state"] == "running" and peer.process.startups == 1
    remote.file += b"3,0.3,5\r\n"
    assert b64decode(read(client, url, second)["block"]) == b"3,0.3,5\r\n"
    remote.file = b""
    client.portal.call(peer.close)
    for receipt, data in ((first["receipt"], CSV), (second["receipt"], observed)):
        response = save(client, url, receipt, data)
        assert response.status_code == 201, response.text
        run = response.json()
        assert run["sha256"] == receipt["sha256"] == sha256(data).hexdigest()
        assert (run["seed"], run["dataset"], run["evaluation"]) == (0, "synthetic", "holdout")
        params = client.get("/api/experiment-details").json()[str(run["id"])]["parameters"]
        assert params["observed_at"] == receipt["observed_at"]
        assert params["snapshot_bytes"] == len(data)
        assert params["artifact"] == PATH and params["job_id"] == second["job"]["id"]
        assert params["snapshot_sha256"] == run["sha256"]
        assert params["requested_executable"] == "python3"
        assert params["unit_executable"] == "/usr/bin/python3"
        assert params["cuda_visible_devices"] is None
    source = client.get(f"/api/runs/{run['id']}/source?epoch=2&metric=loss").json()
    assert (source["line"], source["column"], source["value"]) == (5, 2, None)
    assert source["sha256"] == sha256(observed).hexdigest()
    assert len(client.get(JOBS).json()[0]["results"]) == 2


def test_restart_rewrite_rotation_and_unterminated_last_line(client, job):
    peer, url = job
    remote = peer.process.linux
    remote.file = CSV + b"1,0.2,1\r\n"
    frame = read(client, url)
    assert frame["reset_reason"] == "initial"
    for reason in ("rewritten", "rotated", "truncated", "rotated"):
        if reason == "rewritten":
            remote.file = remote.file.replace(b"0.5", b"0.3")
        elif reason == "truncated":
            remote.file = CSV
        elif remote.file == CSV:
            remote.boot = "another-boot"
        else:
            remote.inode += 1
        frame = read(client, url, frame)
        assert frame["reset_reason"] == reason and b64decode(frame["block"]) == remote.file
    remote.file += b"1,0.1,3"
    last = read(client, url, frame)
    assert last["receipt"]["length"] == len(CSV)
    peer.process.done = True
    final = read(client, url, last)
    assert final["job"]["state"] == "succeeded" and not final["block"]
    assert final["receipt"]["length"] == len(remote.file)
    assert save(client, url, final["receipt"], remote.file).json()["row_count"] == 2


def test_invalid_receipts_and_paths_are_not_archived(client, job, monkeypatch):
    peer, url = job
    for path in ("../file.csv", "/anything.csv", "file.jsonl", "a//file.csv"):
        assert client.post(url + "/metrics", json={"path": path}).status_code == 422
    assert peer.process.reads == 0
    peer.process.linux.file = CSV
    receipt = read(client, url)["receipt"]
    for data in (CSV + b"\n", CSV[:-1], CSV.replace(b"0.5", b"0.4")):
        assert save(client, url, receipt, data).status_code == 409
    assert save(client, url, receipt, CSV, "another.csv").status_code == 409
    assert save(client, url.replace("/1/", "/2/"), receipt, CSV).status_code == 404
    other = submit(client).json()
    assert save(client, JOBS + "/" + other["id"], receipt, CSV).status_code == 409
    assert save(client, url, {**receipt, "observed_at": "later"}, CSV).status_code == 409
    monkeypatch.setattr("researchflow.remote.metrics._KEY", b"restarted")
    assert save(client, url, receipt, CSV).status_code == 409
    assert not any(item["results"] for item in client.get(JOBS).json())


def test_chunk_boundary_and_unstable_or_unsafe_files(client, job, monkeypatch):
    peer, url = job
    remote = peer.process.linux
    monkeypatch.setattr(metric_probe, "CHUNK", 7)
    remote.file = "epoch,准确率\n1,0.3\n".encode()
    data, frame = b"", None
    while len(data) < len(remote.file):
        frame = read(client, url, frame)
        chunk = b64decode(frame["block"])
        assert 0 < len(chunk) <= 7
        data += chunk
        assert frame["cursor"] == len(data)
        assert frame["stamp"] == sha256(data).hexdigest()
    assert data == remote.file
    remote.changing = True
    assert read(client, url, frame)["status"] == "changing"
    remote.changing = False
    for kind, owner in ((stat.S_IFLNK, 1000), (stat.S_IFIFO, 1000), (stat.S_IFREG, 2000)):
        remote.kind, remote.owner = kind, owner
        assert client.post(url + "/metrics", json={"path": PATH}).status_code == 409
    remote.kind, remote.owner = stat.S_IFREG, 1000
    remote.file = b"x" * (MAX_CSV_BYTES + 1)
    assert client.post(url + "/metrics", json={"path": PATH}).status_code == 413
