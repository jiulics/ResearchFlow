"""Observe synthetic, changing log files through the shipped external process probe."""

import asyncio
from hashlib import sha256

import pytest

from researchflow.remote.watch_models import Position
from researchflow.remote.watch_reader import observe

from .probe_files import ProbeHost

LIMIT = 16384
WINDOW = 65536


@pytest.fixture
def host(tmp_path):
    return ProbeHost(tmp_path / "train.log")


def sample(host, previous=None, *, status="ok"):
    target = {"pid": 305, "log_path": "/work/train.log"}
    position = Position.model_validate(previous or {})
    result, _, chunk = asyncio.run(observe(host, target, position))
    assert result["state"] == "observed"
    assert result["log_status"] == status
    return chunk


def replace(path, start, value):
    with path.open("r+b") as stream:
        stream.seek(start)
        stream.write(value)


def test_middle_loss_rewrite_discards_stale_visible_bytes_even_with_identical_edges(host):
    log = host.linux
    old = b"a" * 240 + b" loss=0.10 " + b"x" * 240
    log.current.write_bytes(old)
    first = sample(host)
    assert first["log"] == old.decode()
    replace(log.current, old.index(b"0.10"), b"0.95")
    log.append(b"\nfinal\n")
    frame = sample(host, first)
    assert frame["reset_reason"] == "rewritten"
    assert frame["log"] == log.current.read_text("utf-8")
    assert "0.10" not in frame["log"] and "0.95" in frame["log"]
    log.append(b"next\n")
    resumed = sample(host, frame)
    assert resumed["log"] == "next\n" and resumed["reset_reason"] is None


def test_mixed_read_does_not_stamp_a_revision_never_shown(host):
    log = host.linux
    log.current.write_bytes(b"loss=0.1\n")
    frame = sample(host)
    log.append(b"finished\n")
    log.reads.clear()
    log.after[1] = lambda: replace(log.current, 5, b"0.9")
    assert sample(host, frame, status="unreadable") is None
    resumed = sample(host, frame)
    assert resumed["reset_reason"] == "rewritten" and resumed["log"] == "loss=0.9\nfinished\n"


def test_utf8_pending_across_polls_rotation_and_truncation(host, tmp_path):
    log = host.linux
    text = "轮🍎".encode()
    log.current.write_bytes(text[:1])
    current = sample(host)
    assert current["cursor"] == 0 and current["log"] == ""
    received = ""
    for byte in text[1:]:
        log.append(bytes([byte]))
        current = sample(host, current)
        received += current["log"]
        assert current["reset_reason"] is None
    assert received == "轮🍎" and current["cursor"] == len(text)
    log.current = tmp_path / "next.log"
    log.current.write_bytes(b"new file")
    rotated = sample(host, current)
    assert rotated["log"] == "new file" and rotated["reset_reason"] == "rotated"
    log.current.write_bytes(b"new")
    truncated = sample(host, rotated)
    assert truncated["log"] == "new" and truncated["reset_reason"] == "truncated"


@pytest.mark.parametrize("symbol,new,units", [("A", "B", 1), ("中", "新", 1), ("🍎", "🍌", 2)])
def test_only_the_bounded_display_window_is_hashed_locally(host, symbol, new, units):
    log = host.linux
    start = 2 * 1024 * 1024
    log.current.write_bytes(b"x" * start)
    current = sample(host)
    assert current["log"] == "x" * LIMIT
    raw = (symbol * (60000 // units)).encode()
    log.append(raw)
    received = ""
    while current["cursor"] < start + len(raw):
        log.reads.clear()
        current = sample(host, current)
        assert current["reset_reason"] is None
        assert current["log"] and len(current["log"].encode()) <= LIMIT
        assert max(size for _, size in log.reads) <= LIMIT
        assert sum(size for _, size in log.reads) <= 2 * (3 * WINDOW + LIMIT)
        received += current["log"]
    assert received == raw.decode()
    # Overwrite an invisible prefix. No old bytes should cross the wire.
    replace(log.current, 0, b"Z")
    unchanged = sample(host, current)
    assert unchanged["reset_reason"] is None and not unchanged["log"]
    # Replace a visible line more than one sample behind, then append.
    replace(log.current, start, new.encode())
    log.append(b"\nnext\n")
    update = sample(host, unchanged)
    assert update["reset_reason"] == "rewritten" and update["log"].endswith("\nnext\n")
    assert "\ufffd" not in update["log"]


def test_old_edge_only_token_resets_once_then_follows_incrementally(host):
    log = host.linux
    original = b"fixture" * 60
    log.current.write_bytes(original)
    old = sample(host)
    old["stamp"] = sha256(original[:128] + original[-128:]).hexdigest()
    update = sample(host, old)
    assert update["reset_reason"] == "rewritten" and update["log"] == original.decode()
    log.append(b"delta")
    resumed = sample(host, update)
    assert resumed["reset_reason"] is None and resumed["log"] == "delta"


def test_split_surrogate_at_display_start_does_not_affect_the_next_checkpoint(host):
    log = host.linux
    log.current.write_bytes("🍎".encode())
    frame = sample(host)
    log.append(b"a" * (WINDOW - 1))
    while frame["more"] or frame["cursor"] < log.current.stat().st_size:
        before = frame["cursor"]
        frame = sample(host, frame)
        assert frame["cursor"] > before
        assert frame["reset_reason"] is None
    # JS slice(-65536) splits the leading emoji. The renderer drops its lone low surrogate.
    replace(log.current, 0, "🍌".encode())
    unchanged = sample(host, frame)
    assert not unchanged["log"] and unchanged["reset_reason"] is None
    replace(log.current, 4, b"z")
    assert sample(host, unchanged)["reset_reason"] == "rewritten"


def test_corrupt_utf8_does_not_shift_raw_offsets_or_weaken_window_validation(host):
    log = host.linux
    log.current.write_bytes(b"a" * LIMIT)
    frame = sample(host)
    log.append(b"\xff" + "轮".encode() * 20000)
    output = ""
    while frame["cursor"] < log.current.stat().st_size:
        before = frame["cursor"]
        frame = sample(host, frame)
        assert frame["cursor"] > before
        output += frame["log"]
        assert frame["reset_reason"] is None
    assert output == "\ufffd" + "轮" * 20000
    replace(log.current, LIMIT + 1, "次".encode())
    assert sample(host, frame)["reset_reason"] == "rewritten"
