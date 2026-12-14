"""A missing user service is not evidence of success, failure or remote termination."""

from types import SimpleNamespace

import pytest

from researchflow.remote import store

from .recovery_peer import CONFIRM, MISSING, check, detach, missing
from .recovery_peer import host as host
from .test_project_home import create, get, linked
from .test_remote import JOBS, ROOT, submit


@pytest.mark.parametrize("action", ["refresh", "metrics", "follow"])
@pytest.mark.parametrize("status", [403, 412, 502])
def test_interrupted_check_then_resume_without_another_launch(client, host, status, action):
    assert check(client, host)["state"] == "running"
    host.unavailable = status
    for _ in range(2):
        result = client.post(
            host.url + "/" + action, json={"path": "results.csv"} if action == "metrics" else {}
        )
        assert result.status_code == status
        assert client.get(JOBS).json()[0]["state"] == "unknown"
    host.unavailable = 0
    assert detach(client, host).status_code == 409
    current = check(client, host)
    assert [event["state"] for event in current["events"]] == [
        "preparing",
        "submitted",
        "running",
        "unknown",
        "running",
    ]
    assert all(cmd.startswith("systemctl --user show ") for cmd in host.calls)


@pytest.mark.parametrize(
    "status,reply",
    [
        (1, ""),
        (4, ""),
        (1, MISSING),
        (0, "LoadState=error\n"),
        (0, "LoadState=not-found\nActiveState=active\n"),
        (0, "LoadState=loaded\nLoadState=not-found\n"),
    ],
)
def test_only_an_unambiguous_missing_unit_can_be_detached(client, host, status, reply):
    host.reply = status, reply
    assert check(client, host)["state"] == "unknown"
    before = host.connections
    assert detach(client, host).status_code == 409
    assert host.connections == before


def test_confirmation_requires_server_and_explicit_detach(client, host):
    original = missing(client, host)
    before = host.connections
    for payload in (
        {},
        {"confirmed": False},
        {"confirmed": True},
        {"confirmed": "stop"},
        CONFIRM | {"extra": 1},
    ):
        assert client.post(host.url + "/detach", json=payload).status_code == 422
    assert client.post(host.url.replace("/1/", "/2/") + "/detach", json=CONFIRM).status_code == 404
    assert host.connections == before
    assert client.delete(ROOT + "/1").status_code == 409
    assert client.post(host.url + "/retry", json={"confirmed": True}).status_code == 409
    assert client.get(JOBS).json() == [original]


@pytest.mark.parametrize(
    "changed", ["offline", "denied", "directory", "recovered", "succeeded", "unknown"]
)
def test_detach_rechecks_status_and_keeps_the_actual_result(client, host, changed):
    missing(client, host)
    host.reply = None
    if changed == "offline":
        host.unavailable = 502
    elif changed == "denied":
        host.unavailable = 403
    elif changed == "directory":
        host.directory += "-another-job"
    elif changed == "succeeded":
        host.reply = (0, host.loaded(extra="SubState=exited\nExecMainStatus=0\n"))
    elif changed == "unknown":
        host.reply = (1, "")
    response = detach(client, host)
    assert response.status_code == {"offline": 502, "denied": 403}.get(changed, 409)
    current = client.get(JOBS).json()[0]
    assert current["state"] == {"recovered": "running", "succeeded": "succeeded"}.get(
        changed, "unknown"
    )
    assert "detached" not in [event["state"] for event in current["events"]]
    assert all(call.startswith("systemctl --user show ") for call in host.calls)


def test_confirmed_detach_keeps_sources_and_excludes_locally_finished_tasks(client, host):
    create(client, "projects", name="Synthetic")
    linked(client, "jobs", host.key)
    source = "/api/documents/sources/jobs/" + host.key
    result = client.post(host.url + "/results", json={"path": "results.csv"})
    assert result.status_code == 201
    original = missing(client, host)
    assert get(client, "/overview")["jobs"][0]["state"] == "missing"
    assert client.get(source).json()["state"] == "missing"
    host.reply = (0, MISSING)
    before = host.calls.copy()
    result = detach(client, host)
    assert result.is_success, result.text
    detached = result.json()
    assert len(host.calls) == len(before) + 1 and host.calls[-1].startswith(
        "systemctl --user show "
    )
    assert detached["state"] == "detached" and "未知" in detached["message"]
    assert detached["events"][:-1] == original["events"]
    for field in ("files", "directory", "context", "results", "argv"):
        assert detached[field] == original[field]
    assert get(client, "/overview")["jobs"] == get(client, "/1/home")["jobs"] == []
    assert get(client, "/1/home")["counts"]["jobs"] == 1
    assert client.get(source).json()["state"] == "detached"
    before = host.connections
    assert check(client, host) == detached
    assert detach(client, host).status_code == 409
    assert client.post(host.url + "/stop", json={"confirmed": True}).status_code == 409
    assert client.delete(ROOT + "/1").status_code == 204
    assert host.connections == before
    assert store.job(host.key)["results"] == original["results"]
    assert client.get("/api/runs/1/source?epoch=0&metric=AP").json()["value"] == 0.345


def test_retry_only_after_separate_confirmation_and_verified_code(client, host):
    missing(client, host)
    original = detach(client, host).json()
    assert client.post(host.url + "/retry", json=CONFIRM).status_code == 422
    source = host.directory + "/train.py"
    previous = host.files[source]
    host.files[source] = b"modified"
    assert client.post(host.url + "/retry", json={"confirmed": True}).status_code == 409
    assert client.get(JOBS).json() == [original]
    host.files[source] = previous
    retry = client.post(host.url + "/retry", json={"confirmed": True}).json()
    assert retry["retry_of"] == host.key and retry["directory"] != original["directory"]
    assert retry["state"] == "submitted" and retry["files"] == original["files"]
    assert store.job(host.key) == original
    assert sum(c.startswith("systemd-run") for c in host.calls) == 1
    assert not any(c.startswith("systemctl --user stop") for c in host.calls)


@pytest.mark.parametrize("code", [None, -1])
def test_missing_launch_exit_code_is_uncertain_not_finished(client, host, monkeypatch, code):
    original = host.run

    async def lost(command, **kwargs):
        if command.startswith("systemd-run"):
            return SimpleNamespace(exit_status=code)
        return await original(command, **kwargs)

    monkeypatch.setattr(host, "run", lost)
    job = submit(client).json()
    assert job["state"] == "unknown"
    assert client.post(JOBS + "/" + job["id"] + "/refresh").json()["state"] == "running"
