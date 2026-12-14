"""Track exactly what was selected and reported, without executing an interpreter."""

import json
import shlex
from types import SimpleNamespace

import pytest

from researchflow.remote import store, transport

from .fake_ssh import FakeHost
from .test_remote import JOBS, PROFILE, ROOT, TRAIN, submit

EXE = "/opt/fit/bin/python3"


class ContextHost(FakeHost):
    unit_path = EXE
    uname = "Linux 6.11.0-123-generic x86_64\n"

    async def run(self, command, **kwargs):
        if command == "/usr/bin/uname -srm":
            self.calls.append(command)
            return SimpleNamespace(exit_status=0, stdout=self.uname)
        reply = await super().run(command, **kwargs)
        if command.startswith("systemctl --user show ") and "ExecStart" in command:
            reply.stdout += "ExecStart={ path=" + self.unit_path + " ; argv[]=private-marker ; }\n"
        return reply


@pytest.fixture
def host(client, monkeypatch):
    host = ContextHost()
    monkeypatch.setattr(transport, "session", host.session)
    assert client.post(ROOT, json=PROFILE).status_code == 201
    return host


def record(client, url):
    run = client.post(url + "/results", json={"path": "results.csv"})
    assert run.status_code == 201, run.text
    return client.get("/api/experiment-details").json()[str(run.json()["id"])]


@pytest.mark.parametrize("devices", [None, [], [2, 0]])
def test_confirmed_executable_and_cuda_are_separate_from_host_versions(client, host, devices):
    config = {**TRAIN, "cuda_visible_devices": devices, "executable": EXE}
    result = submit(client, config)
    assert result.status_code == 201, result.text
    job = result.json()
    url = JOBS + "/" + job["id"]
    context = job["context"]
    assert context["launch"] == {
        "requested": EXE,
        "unit_executable": None,
        "cuda_visible_devices": devices,
    }
    assert context["environment"] == {
        "system": "Linux",
        "kernel": "6.11.0-123-generic",
        "machine": "x86_64",
    }
    assert context["code_source"] == {"base_job_id": None, "reused_paths": []}
    assert [cmd for cmd in host.calls if EXE in cmd] == [host.calls[-1]]
    assert len(host.calls) == 3 and host.calls[1] == "/usr/bin/uname -srm"
    command = shlex.split(host.calls[-1])
    expected = (
        [] if devices is None else ["--setenv=CUDA_VISIBLE_DEVICES=" + ",".join(map(str, devices))]
    )
    assert [arg for arg in command[: command.index("--")] if arg.startswith("--setenv")] == expected
    assert command[command.index("--") + 1 :] == job["argv"]
    observed = client.post(url + "/refresh").json()
    assert observed["context"]["launch"]["unit_executable"] == EXE
    assert "private-marker" not in json.dumps(observed)
    archived = record(client, url)
    assert "python" not in archived["environment"] and "Linux" in archived["environment"]
    params = archived["parameters"]
    assert params["unit_executable"] == params["requested_executable"] == EXE
    assert params["file_count"] == 1 and params["reused_file_count"] == 0
    assert params["cuda_visible_devices"] == (
        None if devices is None else json.dumps(devices, separators=(",", ":"))
    )
    host.unit_path = "/another/python3"
    assert client.post(url + "/refresh").json()["context"] == observed["context"]
    assert "ExecStart" not in host.calls[-1]


@pytest.mark.parametrize(
    "bad", [[False], ["2"], [1.0], [-1], [2**31], [2, 2], "2,0", list(range(129))]
)
def test_cuda_list_rejected_before_ssh(client, host, bad):
    result = submit(client, {**TRAIN, "cuda_visible_devices": bad})
    assert result.status_code == 422 and host.connections == 0


def test_unknown_or_inconsistent_unit_path_is_not_a_verified_interpreter(client, host):
    host.uname = "synthetic invalid output from shell"
    job = submit(client, {**TRAIN, "executable": EXE}).json()
    url = JOBS + "/" + job["id"]
    assert job["context"]["environment"] == {}
    host.directory = "/unexpected"
    assert client.post(url + "/refresh").status_code == 409
    host.directory = job["directory"]
    for candidate in ("/other/bin/python3", "python3", "/usr/bin/yolo", EXE + " unsafe"):
        host.unit_path = candidate
        result = client.post(url + "/refresh").json()
        assert result["context"]["launch"]["unit_executable"] is None
    assert record(client, url)["parameters"]["unit_executable"] is None


def test_yolo_resolution_retains_device_arguments_and_rechecks_on_retry(client, host):
    config = {
        "name": "YOLO",
        "template": "yolo",
        "cuda_visible_devices": [2, 0],
        "arguments": ["device=0"],
    }
    job = submit(client, config).json()
    url = JOBS + "/" + job["id"]
    host.unit_path = "/opt/first/bin/yolo"
    host.state = "failed"
    first = client.post(url + "/refresh").json()
    assert first["context"]["launch"]["unit_executable"] == host.unit_path
    host.unit_path = "/opt/second/bin/yolo"
    host.state = "active"
    retry = client.post(url + "/retry", json={"confirmed": True}).json()
    assert retry["argv"] == ["yolo", "detect", "train", "device=0"]
    assert retry["context"]["launch"]["unit_executable"] is None
    assert retry["context"]["code_source"] == {
        "base_job_id": job["id"],
        "reused_paths": ["train.py"],
    }
    assert "--setenv=CUDA_VISIBLE_DEVICES=2,0" in shlex.split(host.calls[-1])
    new_url = JOBS + "/" + retry["id"]
    assert (
        client.post(new_url + "/refresh").json()["context"]["launch"]["unit_executable"]
        == host.unit_path
    )
    params = record(client, new_url)["parameters"]
    assert params["base_job_id"] == params["retry_of"] == job["id"]
    assert params["reused_file_count"] == 1


@pytest.mark.parametrize("old", [None, {"environment": {"system": "Linux", "python": "3.9"}}])
def test_legacy_receipt_unchanged_on_read_archive_and_retry(client, host, old):
    job = submit(client).json()
    url = JOBS + "/" + job["id"]
    with store.records() as db:
        if old is None:
            db.execute("DELETE FROM training_context WHERE job_id=?", (job["id"],))
        else:
            db.execute(
                "UPDATE training_context SET data=? WHERE job_id=?", (json.dumps(old), job["id"])
            )
    host.state = "failed"
    assert client.post(url + "/refresh").json()["context"] == (old or {})
    assert "ExecStart" not in host.calls[-1]
    summary = record(client, url)
    assert ("SSH 采样" in summary["environment"]) == bool(old)
    assert "unit_executable" not in summary["parameters"]
    retry = client.post(url + "/retry", json={"confirmed": True}).json()
    assert retry["context"]["launch"]["cuda_visible_devices"] is None
    assert "CUDA_VISIBLE_DEVICES" not in host.calls[-1]
    assert client.get(JOBS).json()[-1]["context"] == (old or {})


def test_yolo_without_files_and_retry_with_invalid_saved_selection(client, host):
    config = {"name": "No code", "template": "yolo", "executable": "/opt/fit/bin/yolo"}
    job = client.post(JOBS, data={"config": json.dumps(config), "confirmed": "submit"}).json()
    url = JOBS + "/" + job["id"]
    assert job["files"] == {} and job["context"]["code_sha256"] is None
    assert config["executable"] in host.calls[-1] and "CUDA_VISIBLE_DEVICES" not in host.calls[-1]
    host.state = "failed"
    host.unit_path = "/opt/fit/bin/python3"
    context = client.post(url + "/refresh").json()["context"]
    assert context["launch"]["unit_executable"] is None
    context["launch"]["cuda_visible_devices"] = ["--setenv=OTHER=value"]
    with store.records() as db:
        db.execute(
            "UPDATE training_context SET data=? WHERE job_id=?", (json.dumps(context), job["id"])
        )
    before = list(host.calls)
    assert client.post(url + "/retry", json={"confirmed": True}).status_code == 409
    assert host.calls == before
