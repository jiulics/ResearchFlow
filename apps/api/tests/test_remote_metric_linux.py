"""Verify the real Linux descriptor policy with files confined to pytest's temporary root."""

import json
import os
import subprocess
import sys
from base64 import b64decode

import pytest

from researchflow.middleware import MAX_CSV_BYTES
from researchflow.remote.metric_probe import CHUNK, PROBE

pytestmark = pytest.mark.skipif(sys.platform != "linux", reason="Linux O_PATH and procfs")


def probe(path, previous=None):
    position = {"cursor": 0, "file_id": "", "stamp": ""}
    if previous:
        position = {key: previous[key] for key in position}
    request = dict(position, path=str(path), limit=MAX_CSV_BYTES, chunk=CHUNK, success=False)
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", "-c", PROBE],
        input=json.dumps(request),
        text=True,
        capture_output=True,
        check=True,
        timeout=5,
    )
    return json.loads(result.stdout)


def test_real_linux_file_identity_and_no_link_traversal(tmp_path):
    folder = tmp_path.resolve() / "run"
    folder.mkdir()
    path = folder / "results.csv"
    assert probe(path)["status"] == "missing"
    first = b"epoch,loss\n0,1.0\n"
    path.write_bytes(first)
    old = probe(path)
    assert old["status"] == "ok" and b64decode(old["block"]) == first
    path.write_bytes(first + b"1,0.5\n")
    assert b64decode(probe(path, old)["block"]) == b"1,0.5\n"
    path.rename(folder / "prior.csv")
    path.write_bytes(first + b"1,0.3\n")
    assert probe(path, old)["reset_reason"] == "rotated"
    link = folder / "linked.csv"
    link.symlink_to(path)
    assert probe(link)["status"] == "unreadable"
    linked = folder.parent / "other"
    linked.symlink_to(folder, target_is_directory=True)
    assert probe(linked / path.name)["status"] == "unreadable"
    fifo = folder / "pipe.csv"
    os.mkfifo(fifo)
    assert probe(fifo)["status"] == "unreadable"
