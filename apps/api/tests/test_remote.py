"""Mocked server management, including confirmation, identity and retry boundaries."""

import json
import shlex

import pytest

from researchflow.remote import transport

from .fake_ssh import FakeHost

ROOT = "/api/servers"
JOBS = ROOT + "/1/jobs"
PROFILE = {"host": "example.invalid", "name": "Synthetic", "username": "operator"}
TRAIN = {
    "name": "Test run",
    "template": "python",
    "entry": "train.py",
    "arguments": ["--epochs", "5"],
}


@pytest.fixture
def host(monkeypatch, client):
    remote = FakeHost()
    monkeypatch.setattr(transport, "session", remote.session)
    assert client.post(ROOT, json=PROFILE).status_code == 201
    return remote


def submit(client, body=TRAIN, confirm="submit", filename="train.py"):
    return client.post(
        JOBS,
        data={"config": json.dumps(body), "confirmed": confirm},
        files={"files": (filename, b"# sample script")},
    )


def test_monitor_requires_explicit_connection(client, host):
    assert client.get(ROOT).json() == [{**PROFILE, "id": 1, "port": 22}]
    assert client.get(JOBS).json() == []
    assert host.connections == 0
    assert client.post(ROOT, json={**PROFILE, "password": "forbidden"}).status_code == 422
    result = client.post(ROOT + "/1/sample")
    assert result.status_code == 200 and result.json()["cpu"] == 17.2
    assert len(host.calls) == 1 and host.files == {}
    assert "nvidia-smi" in host.calls[0]
    assert client.delete(ROOT + "/1").status_code == 204


def test_submission_confirmations_and_ownership(client, host):
    assert submit(client, confirm="no").status_code == 422
    assert submit(client, filename="../train.py").status_code == 422
    assert submit(client, {**TRAIN, "entry": "missing.py"}).status_code == 422
    assert submit(client, {**TRAIN, "arguments": ["--password", "example"]}).status_code == 422
    assert host.connections == 0
    job = submit(client).json()
    assert job["state"] == "submitted" and job["argv"] == [
        "python3",
        "-u",
        "train.py",
        "--epochs",
        "5",
    ]
    assert host.files[job["directory"] + "/train.py"] == b"# sample script"
    assert shlex.split(host.calls[-1])[-5:] == job["argv"]
    path = JOBS + "/" + job["id"]
    assert client.post(path + "/log").json()["log"] == "epoch 4\n"
    assert client.post(path + "/refresh").json()["state"] == "running"
    assert client.delete(ROOT + "/1").status_code == 409
    assert client.post(path + "/stop", json={"confirmed": False}).status_code == 422
    assert (
        client.post(path.replace("/1/", "/2/") + "/stop", json={"confirmed": True}).status_code
        == 404
    )
    assert client.post(path + "/retry", json={"confirmed": True}).status_code == 409
    host.directory = "/different-job"
    assert client.post(path + "/stop", json={"confirmed": True}).status_code == 409
    assert not any(cmd.startswith("systemctl --user stop") for cmd in host.calls)
    host.directory = job["directory"]
    stopped = client.post(path + "/stop", json={"confirmed": True}).json()
    assert stopped["state"] == "stopped"
    assert [event["state"] for event in stopped["events"]] == [
        "preparing",
        "submitted",
        "running",
        "unknown",
        "running",
        "stopped",
    ]
    assert "目录" in stopped["events"][3]["message"]
    assert host.calls[-1] == "systemctl --user stop researchflow-" + job["id"] + ".service"
    retried = client.post(path + "/retry", json={"confirmed": True}).json()
    assert retried["retry_of"] == job["id"] and retried["directory"] != job["directory"]
    assert len(host.files) == 4 and len(client.get(JOBS).json()) == 2
    host.files[job["directory"] + "/train.py"] = b"changed"
    assert client.post(path + "/retry", json={"confirmed": True}).status_code == 409


def test_yolo_run_on_user_service(client, host):
    body = {"name": "detector", "template": "yolo", "arguments": ["data=splits.yaml", "epochs=3"]}
    host.available = False
    assert submit(client, body, filename="splits.yaml").status_code == 412
    assert not host.files
    host.available = True
    result = submit(client, body, filename="splits.yaml")
    assert result.status_code == 201 and result.json()["argv"] == [
        "yolo",
        "detect",
        "train",
        *body["arguments"],
    ]
    host.state = "failed"
    record = client.post(JOBS + "/" + result.json()["id"] + "/refresh").json()
    assert record["state"] == "failed" and "1" in record["message"]


def test_unknown_host_fails_before_access(client, monkeypatch, tmp_path):
    monkeypatch.setattr(transport.Path, "home", lambda: tmp_path)
    assert client.post(ROOT, json=PROFILE).status_code == 201
    assert client.post(ROOT + "/1/sample").status_code == 412


def test_incremental_manifest(client, host):
    from hashlib import sha256

    first = submit(client).json()
    files = {"train.py": first["files"]["train.py"], "src/model.py": sha256(b"model").hexdigest()}
    for path in (
        ".git/config.py",
        ".env",
        "weights/a.pt",
        "data/test.txt",
        "key.pem",
        "secret.json",
        "local.json",
        "src/extra.py",
        "ignored/main.py",
        "../other.py",
    ):
        files[path] = sha256(b"excluded").hexdigest()
    plan = {
        "files": files,
        "rules": {"": "local.json\nignored/", "src": "extra.py", "ignored": "!main.py"},
        "base_id": first["id"],
    }
    before = host.connections
    result = client.post(ROOT + "/1/preview", json=plan).json()
    assert host.connections == before
    assert result["reuse"] == ["train.py"] and result["upload"] == ["src/model.py"]
    assert len(result["excluded"]) == 10
    form = {"config": json.dumps(TRAIN), "confirmed": "submit", "manifest": json.dumps(plan)}
    assert (
        client.post(JOBS, data=form, files={"files": ("model.py", b"changed")}).status_code == 409
    )
    assert host.connections == before
    r = client.post(JOBS, data=form, files={"files": ("model.py", b"model")})
    assert r.status_code == 201, r.text
    second = r.json()
    assert second["directory"] != first["directory"]
    assert second["context"]["code_source"] == {
        "base_job_id": first["id"],
        "reused_paths": ["train.py"],
    }
    assert host.files[second["directory"] + "/train.py"] == b"# sample script"
    assert host.files[second["directory"] + "/src/model.py"] == b"model"
    host.files[first["directory"] + "/train.py"] = b"changed"
    r = client.post(JOBS, data=form, files={"files": ("model.py", b"model")})
    assert r.status_code == 409


def test_sample_retention_and_artifact_provenance(client, host):
    assert not client.get(ROOT + "/1/samples").json()
    first = client.post(ROOT + "/1/sample").json()
    client.post(ROOT + "/1/sample")
    history = client.get(ROOT + "/1/samples").json()
    assert len(history) == 2 and history[0] == first
    job = submit(client).json()
    path = JOBS + "/" + job["id"] + "/results"
    for invalid in ("../different.csv", "/outside.csv", "another.log"):
        assert client.post(path, json={"path": invalid}).status_code == 422
    result = client.post(
        path, json={"path": "results.csv", "seed": 0, "dataset": "test", "evaluation": "val"}
    )
    assert result.status_code == 201, result.text
    run = result.json()
    assert run["dataset"] == "test" and run["seed"] == 0 and run["evaluation"] == "val"
    assert job["id"][:8] in run["name"]
    source = client.get("/api/runs/1/source?epoch=0&metric=AP").json()
    assert source["line"] == 2 and source["value"] == 0.345 and source["sha256"] == run["sha256"]
