"""Synthetic file rewrites at SFTP packet boundaries and between polls."""

import asyncio
from base64 import b64decode
from contextlib import asynccontextmanager
from hashlib import sha256
from types import SimpleNamespace

import asyncssh
import pytest
from fastapi import HTTPException

from researchflow.remote import transport
from researchflow.remote.follow import CHUNK, Position, chunk

from .fake_ssh import FakeHost
from .test_remote import JOBS, PROFILE, ROOT, submit
from .test_remote_metrics import job as job
from .test_remote_metrics import read as read_curve
from .test_remote_metrics import save as archive

OLD = b"epoch,loss\n0,0.1\n1,0.2\n"
NEW = b"epoch,loss\n0,0.8\n1,0.9\n"
MIXED = OLD[:-6] + NEW[-6:]


class ReplacingHost(FakeHost):
    """Each open sees the bytes current at that point, including a possible torn transfer."""

    @asynccontextmanager
    async def open(self, path, mode):
        if not path.endswith("/results.csv"):
            async with super().open(path, mode) as output:
                yield output
            return
        assert mode == "rb"
        version = self.versions.pop(0)
        if version is None:
            raise asyncssh.SFTPNoSuchFile("removed")

        async def read(limit):
            return version[:limit]

        yield SimpleNamespace(read=read)


@pytest.mark.parametrize(
    "versions", [(MIXED, NEW), (OLD, NEW), (OLD, OLD + b"2,0.3\n"), (OLD, OLD[:-6]), (OLD, None)]
)
def test_direct_import_rejects_torn_reads_and_can_resume(client, monkeypatch, versions):
    host = ReplacingHost()
    monkeypatch.setattr(transport, "session", host.session)
    assert client.post(ROOT, json=PROFILE).status_code == 201
    task = submit(client).json()
    url = JOBS + "/" + task["id"] + "/results"
    host.versions = list(versions)
    body = {"path": "results.csv"}
    assert client.post(url, json=body).status_code == 409
    assert client.get(JOBS).json()[0]["results"] == []
    assert client.get("/api/runs").json() == []
    host.versions = [NEW, NEW]
    response = client.post(url, json=body)
    assert response.status_code == 201, response.text
    run = response.json()
    assert len(client.get(JOBS).json()[0]["results"]) == 1
    for epoch, loss in enumerate((0.8, 0.9)):
        data = client.get(f"/api/runs/{run['id']}/source?epoch={epoch}&metric=loss").json()
        assert data["value"] == loss and data["sha256"] == run["sha256"]


class Log:
    def __init__(self, data, replacement=None):
        self.data = data
        self.replacement = replacement
        self.transfers = []

    async def stat(self):
        return SimpleNamespace(size=len(self.data))

    async def read(self, count, *, offset):
        data = self.data[offset : offset + count]
        self.transfers.append(len(data))
        if self.replacement is not None:
            self.data, self.replacement = self.replacement, None
        return data


def read(log, after=None, finished=False):
    return asyncio.run(chunk(log, Position(**(after or {})), finished))


def test_same_suffix_rotation_cannot_preserve_the_old_epoch():
    content = b"prefix\nloss 0.1\n" + b"#" * 400
    old = read(Log(content))
    changed = content.replace(b"0.1", b"0.8") + b"\nnext epoch\n"
    new = read(Log(changed), old)
    assert new["reset"] and new["log"] == changed.decode()
    following = read(Log(changed + b"finished\n"), new, True)
    assert not following["reset"] and following["log"] == "finished\n"


def test_rewrite_during_read_cannot_lend_new_checkpoint_to_old_bytes():
    log = Log(b"loss 0.1\n", b"loss 0.8\n")
    with pytest.raises(HTTPException) as failure:
        read(log, finished=True)
    assert failure.value.status_code == 409
    current = read(log, finished=True)
    assert current["reset"] and current["log"] == "loss 0.8\n"


@pytest.mark.parametrize("last", [b"", b"complete\n"])
def test_last_poll_checks_previous_lines_before_stopping(last):
    earlier = b"loss 0.1\n"
    frame = read(Log(earlier))
    replacement = b"loss 0.8\n" + last
    log = Log(earlier + last, replacement)
    with pytest.raises(HTTPException) as failure:
        read(log, frame, finished=True)
    assert failure.value.status_code == 409
    current = read(log, frame, finished=True)
    assert current["reset"] and current["log"] == replacement.decode()


@pytest.mark.parametrize("symbol", ["A", "中", "🍎"])
def test_window_checkpoint_covers_earlier_visible_lines_and_is_bounded(symbol):
    prefix = b"x" * (10 * 1024 * 1024)
    log = Log(prefix)
    frame = read(log)
    assert frame["log"] == "x" * CHUNK
    assert max(log.transfers) == CHUNK
    message = (symbol * (61000 if symbol != "🍎" else 31000)).encode()
    log.data += message
    received = ""
    while frame["cursor"] < len(log.data):
        frame = read(log, frame)
        assert not frame["reset"]
        received += frame["log"]
    assert received == message.decode()
    log.transfers.clear()
    assert not read(log, frame)["log"]
    assert sum(log.transfers) <= {"A": 1, "中": 3, "🍎": 2}[symbol] * 65536
    # A same-size replacement well before the most recent 16 KiB is still visible.
    changed = ({"A": "B", "中": "新", "🍎": "🍌"}[symbol]).encode()
    log.data = prefix + changed + message[len(changed) :] + b"\nnext"
    reset = read(log, frame)
    assert reset["reset"] and reset["log"].endswith("\nnext")
    assert "\ufffd" not in reset["log"]


def test_legacy_checkpoint_restarts_once_then_follows_new_writes():
    data = b"old log" * 50
    old = {"cursor": len(data), "stamp": sha256(data[-128:]).hexdigest()}
    frame = read(Log(data), old)
    assert frame["reset"] and frame["log"] == data.decode()
    updated = read(Log(data + b"next"), frame)
    assert not updated["reset"] and updated["log"] == "next"


def test_same_epoch_rewrite_replaces_the_curve_but_preserves_locked_versions(client, job):
    peer, url = job
    host = peer.process.linux
    tail = b"".join(f"{epoch},0.4\n".encode() for epoch in range(2, 50))
    host.file = OLD + tail
    first = read_curve(client, url)
    host.file = NEW + tail
    current = read_curve(client, url, first)
    assert current["reset_reason"] == "rewritten"
    assert b64decode(current["block"]) == NEW + tail
    host.file += b"1,0.7\n"
    invalid = read_curve(client, url, current)
    assert archive(client, url, invalid["receipt"], host.file).status_code == 422
    client.portal.call(peer.close)
    for frame, expected in ((first, 0.1), (current, 0.8)):
        raw = b64decode(frame["block"])
        result = archive(client, url, frame["receipt"], raw)
        assert result.status_code == 201
        run = result.json()
        assert run["row_count"] == 50 and run["sha256"] == sha256(raw).hexdigest()
        point = client.get(f"/api/runs/{run['id']}/source?epoch=0&metric=loss").json()
        assert point["line"] == 2 and point["value"] == expected
    assert len(client.get(JOBS).json()[0]["results"]) == 2
