"""Run via tests/integration/linux_training.sh on disposable GitHub Linux runners only."""

import json
import os
import subprocess
import time
from hashlib import sha256
from pathlib import Path

import pytest

from .linux_external_runner import verify_external_process
from .linux_metrics_runner import (
    archive,
    finish_curve,
    read,
    result_file,
    verify_running_curve,
    wait_for_flush,
)
from .linux_test_host import JOBS, UserServices, submit
from .remote_loopback import Peer


def wait_for_results(client, url):
    deadline = time.monotonic() + 30
    output = ""
    position = {}
    while time.monotonic() < deadline:
        response = client.post(url + "/follow", json=position)
        assert response.status_code == 200, response.text
        update = response.json()
        output = ("" if update["reset"] else output) + update["log"]
        position = {name: update[name] for name in ("cursor", "stamp")}
        state = update["job"]["state"]
        if state == "succeeded":
            assert "epoch 0 loss" in output and "epoch 5 loss" in output
            return
        assert state in ("submitted", "running"), update
        time.sleep(0.2)
    raise AssertionError("Synthetic CPU fit did not finish within 30 seconds")


def verify_artifact(client, job, url):
    result = client.post(url + "/results", json={"path": "results.csv", "dataset": "Synthetic"})
    assert result.status_code == 201, result.text
    run = result.json()
    raw = (Path(job["directory"]) / "results.csv").read_bytes()
    assert run["sha256"] == sha256(raw).hexdigest()
    assert run["row_count"] == 6
    source = f"/api/runs/{run['id']}/source?metric=loss&epoch="
    start, end = [client.get(source + i).json() for i in ("0", "5")]
    assert 0 < end["value"] < start["value"] and end["line"] == 7
    assert end["sha256"] == run["sha256"]
    fields = client.get("/api/experiment-details").json()[str(run["id"])]["parameters"]
    runtime = json.loads((Path(job["directory"]) / "runtime.json").read_text())
    assert runtime == [job["argv"][0], "2,0"]
    assert fields["requested_executable"] == fields["unit_executable"] == runtime[0]
    assert fields["cuda_visible_devices"] == "[2,0]"
    print("Training context: isolated virtual environment and CUDA selection matched.")
    print("Synthetic fit with SSH, SFTP and systemd --user:", start["value"], "->", end["value"])


@pytest.fixture
def peer(client, tmp_path, monkeypatch):
    assert os.environ["RF_RUNNER_ENVIRONMENT"] == "github-hosted"
    assert os.environ["GITHUB_ACTIONS"] == "true" and os.environ["RUNNER_OS"] == "Linux"
    scratch = Path(os.environ["RF_TEST_SSH_HOME"])
    assert tmp_path.is_relative_to(scratch) and scratch == Path.home()
    assert Path(os.environ["SSH_AUTH_SOCK"]) == scratch / "agent.sock"
    root = tmp_path / "work"
    root.mkdir()
    commands = UserServices(root)
    host = Peer(root, str(root), commands)
    subprocess.run(["ssh-add", "-"], input=host.client_key.export_private_key(), check=True)
    client.portal.call(host.listen)
    try:
        host.register(client, monkeypatch, real_agent=True)
        yield host, commands, root
    finally:
        client.portal.call(host.close)
        commands.clean_up()


def test_user_training(client, peer):
    host, commands, root = peer
    sample = client.post("/api/servers/1/sample")
    assert sample.status_code == 200 and sample.json()["memory"]["total"] > 0
    assert sample.json()["network_seconds"] > 0 and isinstance(sample.json()["network"], list)
    verify_external_process(client, root)
    job, url = submit(client, commands)
    checkpoint = verify_running_curve(client, host, job, url)
    wait_for_results(client, url)
    finish_curve(client, job, url, checkpoint)
    verify_artifact(client, job, url)


def test_unknown_result_after_transient_unit_retired(client, peer):
    host, commands, _ = peer
    job, url = submit(client, commands)
    file = result_file(job)
    wait_for_flush(file, 1)
    initial = read(client, url, file, 2)
    confirmation = {"confirmed": "detach"}
    client.portal.call(host.close)
    try:
        response = client.post(url + "/refresh")
        assert response.status_code == 502
        assert client.get(JOBS).json()[0]["state"] == "unknown"
        assert client.post(url + "/detach", json=confirmation).status_code == 409
        (file.parent / "continue-1").touch()
        (file.parent / "continue-3").touch()
        commands.retire_completed_fit()
        assert len(file.read_bytes().splitlines()) == 7
        archive(client, url, job, file, initial, 2)
    finally:
        client.portal.call(host.listen)

    reply = client.post(url + "/refresh")
    assert reply.status_code == 200 and reply.json()["state"] == "missing", reply.text
    assert client.post(url + "/detach", json={}).status_code == 422
    checks = commands.inspections
    result = client.post(url + "/detach", json=confirmation)
    assert result.status_code == 200 and result.json()["state"] == "detached", result.text
    assert commands.inspections == checks + 1
    assert client.post(url + "/detach", json=confirmation).status_code == 409
    assert client.post(url + "/refresh").json()["state"] == "detached"
    assert commands.inspections == checks + 1
    (saved,) = client.get(JOBS).json()
    assert saved["id"] == job["id"] and saved["state"] == "detached"
    assert saved["results"][0]["sha256"] == initial.receipt["sha256"]
    print("Recovery: lost SSH, retained snapshot, rechecked missing unit and detached locally.")
