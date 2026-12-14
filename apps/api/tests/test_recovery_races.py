"""Force competing requests to complete in the opposite order without timing assumptions."""

import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Event
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from researchflow.remote import follow, metric_probe, store, training

from .recovery_peer import CONFIRM, MISSING, check, detach, missing
from .recovery_peer import host as host
from .test_remote import JOBS, submit


@contextmanager
def delayed(client, host, action="refresh", payload=None):
    started, release = Event(), Event()

    async def block():
        started.set()
        assert await asyncio.to_thread(release.wait, 8)

    host.delay = block
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(client.post, host.url + "/" + action, json=payload or {})
        try:
            assert started.wait(5)
            yield pending
        finally:
            release.set()


@pytest.mark.parametrize("result", ["not-found", "offline", "exit", "conflict"])
def test_old_response_cannot_replace_a_newer_successful_check(client, host, result):
    first = check(client, host)
    host.reply = {
        "not-found": (4, MISSING),
        "offline": HTTPException(502, "Delayed disconnect"),
        "exit": (0, host.loaded(extra="SubState=exited\nExecMainStatus=0\n")),
        "conflict": (0, "LoadState=loaded\nWorkingDirectory=/other\n"),
    }[result]
    with delayed(client, host) as late:
        host.reply = None
        current = check(client, host)
    assert late.result().status_code == {"offline": 502, "conflict": 409}.get(result, 200)
    assert current["state"] == "running" and current["events"] == first["events"]
    assert store.job(host.key) == current


@pytest.mark.parametrize("terminal", ["succeeded", "failed", "stopped", "detached"])
def test_late_response_does_not_bind_an_executable_to_a_finished_job(client, host, terminal):
    if terminal == "detached":
        missing(client, host)
    host.reply = 0, host.loaded(extra="ExecStart={ path=/usr/bin/python3 ; }\n")
    with delayed(client, host) as late:
        if terminal == "detached":
            host.reply = 4, MISSING
            final = detach(client, host).json()
        else:
            host.reply = {
                "succeeded": (0, host.loaded(extra="SubState=exited\nExecMainStatus=0\n")),
                "failed": (0, host.loaded("failed", extra="ExecMainStatus=2\n")),
                "stopped": (0, host.loaded("inactive")),
            }[terminal]
            final = check(client, host)
    assert final["state"] == terminal
    assert late.result().json() == store.job(host.key) == final
    assert final["context"]["launch"]["unit_executable"] is None


@pytest.mark.parametrize("next_state", ["running", "missing", "detached"])
def test_confirmation_expires_when_a_competing_request_changes_the_receipt(
    client, host, next_state
):
    missing(client, host)
    with delayed(client, host, "detach", CONFIRM) as late:
        if next_state == "detached":
            current = detach(client, host).json()
        else:
            host.reply = None
            current = check(client, host)
            if next_state == "missing":
                current = missing(client, host)
    assert current["state"] == next_state
    assert late.result().status_code == 409
    assert store.job(host.key) == current
    assert all(c.startswith("systemctl --user show ") for c in host.calls)


def test_stale_stop_does_not_control_a_detached_job(client, host):
    check(client, host)
    with delayed(client, host, "stop", {"confirmed": True}) as late:
        missing(client, host)
        detached = detach(client, host).json()
    assert late.result().status_code == 409 and store.job(host.key) == detached
    assert all(c.startswith("systemctl --user show ") for c in host.calls)


def test_submission_interrupted_by_outer_timeout_can_be_checked_again(client, host, monkeypatch):
    original = host.run

    async def interrupt(command, **kwargs):
        if command.startswith("systemd-run"):
            raise asyncio.CancelledError
        return await original(command, **kwargs)

    monkeypatch.setattr(host, "run", interrupt)
    request = training.Training(name="Test", template="python", entry="train.py")
    bundle = training.Bundle({"train.py": b"# test"}, {}, "")
    with pytest.raises(asyncio.CancelledError):
        asyncio.run(training.submit(1, request, bundle))
    job = next(j for j in client.get(JOBS).json() if j["id"] != host.key)
    assert job["state"] == "unknown"
    observed = client.post(JOBS + "/" + job["id"] + "/refresh")
    assert observed.json()["state"] == "running"


def test_in_flight_submission_is_not_a_missing_unit(client, host, monkeypatch):
    started, release = Event(), Event()
    original = host.run

    async def launch(command, **kwargs):
        if command.startswith("systemd-run"):
            started.set()
            assert await asyncio.to_thread(release.wait, 8)
        return await original(command, **kwargs)

    monkeypatch.setattr(host, "run", launch)
    with ThreadPoolExecutor(max_workers=1) as pool:
        pending = pool.submit(submit, client)
        try:
            assert started.wait(5)
            job = next(j for j in client.get(JOBS).json() if j["id"] != host.key)
            assert job["state"] == "preparing"
            host.reply = 4, MISSING
            path = JOBS + "/" + job["id"]
            assert client.post(path + "/refresh").status_code == 409
            assert client.post(path + "/detach", json=CONFIRM).status_code == 409
        finally:
            release.set()
    assert pending.result().json()["state"] == "submitted"


@pytest.mark.parametrize("action", ["metrics", "follow"])
def test_terminal_transition_while_reading_cannot_return_a_stale_running_job(
    client, host, monkeypatch, action
):
    original = host.run

    async def metrics(command, **kwargs):
        if command == metric_probe.COMMAND:
            store.transition(host.key, "succeeded")
            return SimpleNamespace(exit_status=0, stdout='{"status":"missing"}')
        return await original(command, **kwargs)

    async def log(*_):
        store.transition(host.key, "succeeded")
        return {"log": "sample"}

    monkeypatch.setattr(host, "run", metrics)
    monkeypatch.setattr(follow, "read", log)
    body = {"path": "results.csv"} if action == "metrics" else {}
    response = client.post(host.url + "/" + action, json=body)
    assert response.status_code == 409
    assert check(client, host)["state"] == "succeeded"


def test_detached_job_does_not_finalize_an_unfinished_utf8_character(client, host, monkeypatch):
    missing(client, host)
    assert detach(client, host).json()["state"] == "detached"

    async def chunk(stream, position, finished):
        assert not finished
        return {"log": "", "more": False}

    monkeypatch.setattr(follow, "chunk", chunk)
    host.calls.clear()
    response = client.post(host.url + "/follow", json={})
    assert response.json()["job"]["state"] == "detached"
    assert not host.calls
