"""No curve receipt is valid if the final CSV moved or grew while being read."""

import asyncio
from base64 import b64decode
from hashlib import sha256

import pytest

from researchflow.remote import metric_probe, metrics, store, transport

from .probe_files import ProbeHost

FIRST = b"epoch,loss\n0,1.0\n"
LAST = b"1,0.5\n"
JOB = dict(id="fixture", server_id=1, created_at="test", state="succeeded", directory="/work")


@pytest.fixture
def host(tmp_path, monkeypatch, database):
    path = tmp_path / "results.csv"
    path.write_bytes(FIRST)
    host = ProbeHost(path)
    # A second local lookup validates the read receipt after remote transfer.
    monkeypatch.setattr(store, "job", lambda key: {JOB["id"]: JOB.copy()}[key])
    monkeypatch.setattr(store, "server", lambda _: {"host": "example.invalid"})
    monkeypatch.setattr(transport, "session", host.session)
    return host


def read(previous=None):
    fields = {k: previous[k] for k in ("stamp", "file_id", "cursor")} if previous else {}
    position = metrics.Position(path="results.csv", **fields)
    return asyncio.run(metrics.read(JOB.copy(), position))


@pytest.mark.parametrize("when", [1, 2])
@pytest.mark.parametrize("resuming", [True, False])
def test_terminal_growth_retries_without_advancing_or_signing_an_old_eof(host, when, resuming):
    first = read() if resuming else None
    linux = host.linux
    linux.reads.clear()
    linux.after[when] = lambda: linux.append(LAST)
    result = read(first)
    assert linux.reads == [(0, 17), (0, 17)]
    assert result == {"job": JOB, "status": "changing"}
    stable = read(first)
    assert b64decode(stable["block"]) == (LAST if first else FIRST + LAST)
    assert stable["cursor"] == stable["size"] == stable["receipt"]["length"] == 23
    assert stable["receipt"]["sha256"] == sha256(FIRST + LAST).hexdigest()
    assert not read(stable)["block"]


@pytest.mark.parametrize("missing", [True, False])
def test_terminal_path_must_still_point_to_the_pinned_file(host, tmp_path, missing):
    first = read()
    linux = host.linux
    original = linux.current
    other = tmp_path / "replacement.csv"
    if not missing:
        other.write_bytes(FIRST.replace(b"1.0", b"0.7"))
        assert original.stat().st_ino != other.stat().st_ino
    linux.reads.clear()
    linux.after[2] = lambda: setattr(linux, "current", other)
    result = read(first)
    assert result == {"job": JOB, "status": "changing"}
    assert original.read_bytes() == FIRST
    current = read(first)
    if missing:
        assert current["status"] == "missing"
    else:
        assert current["reset_reason"] == "rotated"
        assert b64decode(current["block"]) == other.read_bytes()


def test_successful_job_checks_its_file_even_before_the_last_delta(host, monkeypatch):
    monkeypatch.setattr(metric_probe, "CHUNK", 7)
    host.linux.after[1] = lambda: host.linux.append(LAST)
    assert read() == {"job": JOB, "status": "changing"}
    data = b""
    frame = None
    while len(data) < len(FIRST + LAST):
        frame = read(frame)
        assert frame["status"] == "ok"
        delta = b64decode(frame["block"])
        assert 0 < len(delta) <= 7
        data += delta
    assert data == FIRST + LAST
    assert frame["receipt"]["sha256"] == sha256(data).hexdigest()
