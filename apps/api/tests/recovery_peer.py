"""Deterministic status responses using the in-memory host, without any network calls."""

from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from fastapi import HTTPException

from researchflow.remote import transport

from .fake_ssh import FakeHost
from .test_remote import JOBS, PROFILE, ROOT, submit

CONFIRM = {"confirmed": "detach"}
MISSING = "LoadState=not-found\nActiveState=inactive\nSubState=dead\nWorkingDirectory=\n"


class Host(FakeHost):
    unavailable = 0
    reply = None
    delay = None

    @asynccontextmanager
    async def session(self, profile):
        if self.unavailable:
            raise HTTPException(self.unavailable, "Synthetic access error")
        async with super().session(profile):
            yield self

    async def run(self, command, **kwargs):
        if not command.startswith("systemctl --user show researchflow-"):
            return await super().run(command, **kwargs)
        self.calls.append(command)
        reply = self.reply
        if self.delay:
            block, self.delay = self.delay, None
            await block()
        if isinstance(reply, Exception):
            raise reply
        status, fields = reply or (0, self.loaded())
        return SimpleNamespace(exit_status=status, stdout=fields)

    def loaded(self, active="active", extra=""):
        return (
            f"LoadState=loaded\nWorkingDirectory={self.directory}\nActiveState={active}\n" + extra
        )


@pytest.fixture
def host(client, monkeypatch):
    remote = Host()
    monkeypatch.setattr(transport, "session", remote.session)
    assert client.post(ROOT, json=PROFILE).status_code == 201
    job = submit(client).json()
    remote.url = JOBS + "/" + job["id"]
    remote.key = job["id"]
    remote.calls.clear()
    return remote


def check(client, host):
    result = client.post(host.url + "/refresh")
    assert result.is_success, result.text
    return result.json()


def missing(client, host):
    host.reply = 4, MISSING
    job = check(client, host)
    assert job["state"] == "missing"
    return job


def detach(client, host):
    return client.post(host.url + "/detach", json=CONFIRM)
