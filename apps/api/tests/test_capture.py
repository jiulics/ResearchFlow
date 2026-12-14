"""Synthetic native messages, local inbox import and failure handling."""

import json
import os
import struct
import subprocess
import sys
from pathlib import Path

import pytest

from researchflow.services import capture
from researchflow.store import database as connect

ORIGIN = "chrome-extension://" + "a" * 32 + "/"
HOST = "org.researchflow.capture"
BRIDGE = Path(__file__).resolve().parents[2] / "desktop" / "sidecar.py"
ENDPOINT = "/api/capture/import"


def native(tmp_path, data, origin=ORIGIN):
    manifest = tmp_path / "ResearchFlow" / f"{HOST}.json"
    manifest.parent.mkdir(exist_ok=True)
    config = {
        "name": HOST,
        "path": str(Path(sys.executable).resolve()),
        "allowed_origins": [ORIGIN],
    }
    manifest.write_text(json.dumps(config), encoding="utf-8")
    body = json.dumps(data, ensure_ascii=False).encode()
    response = subprocess.run(
        [sys.executable, str(BRIDGE), origin, "--parent-window=0"],
        input=struct.pack("<I", len(body)) + body,
        stdout=subprocess.PIPE,
        env={**os.environ, "LOCALAPPDATA": str(tmp_path)},
        check=True,
        timeout=15,
    ).stdout
    assert struct.unpack("<I", response[:4])[0] == len(response) - 4
    return json.loads(response[4:])


def test_capture_round_trip(client, database, tmp_path):
    message = {
        "metadata": {"title": "合成文献", "authors": ["甲", "乙"], "year": 2024},
        "url": "https://example.org/p/1",
        "doi": "https://doi.org/10.5555/DeMo",
        "arxiv_id": "2401.99999v2",
        "abstract": "合成摘要",
    }
    assert not native(tmp_path, message, ORIGIN.replace("a" * 32, "b" * 32))["ok"]
    assert not (database.parent / "inbox").exists()
    assert native(tmp_path, message)["ok"]
    assert native(tmp_path, {**message, "doi": "10.5555/demo"})["ok"]
    result = client.post(ENDPOINT)
    assert result.status_code == 200, result.text
    assert result.json() == {"count": 1, "failed": 0}
    assert list((database.parent / "inbox").iterdir()) == []
    assert client.post(ENDPOINT).json() == {"count": 0, "failed": 0}
    with connect() as db:
        paper = db.execute("SELECT * FROM papers").fetchone()
        assert paper["title"] == "合成文献"
        assert json.loads(paper["authors"]) == ["甲", "乙"]
        assert paper["arxiv_id"] == "2401.99999v2"
        assert paper["doi"] == "10.5555/demo"
        assert paper["abstract"] == "合成摘要"


@pytest.mark.parametrize("payload", [{"url": "file:///bad"}, {}, {"authors": 1, "title": "a"}])
def test_invalid_native_capture(database, tmp_path, payload):
    assert not native(tmp_path, payload)["ok"]
    assert not (database.parent / "inbox").exists()


def test_capture_mixed_batch(client, database):
    folder = database.parent / "inbox"
    folder.mkdir(parents=True)
    for i in (1, 2):
        paper = {"title": "Example", "url": "https://example.org/p/2", "run_ids": [999]}
        (folder / f"{i}.json").write_text(json.dumps(paper), encoding="utf-8")
    (folder / "broken.json").write_bytes(b"{")
    (folder / "unfinished.tmp").write_bytes(b"x")
    assert client.post(ENDPOINT).json() == {"count": 1, "failed": 1}
    assert sorted(p.name for p in folder.iterdir()) == ["broken.json", "unfinished.tmp"]
    assert client.post(ENDPOINT).json() == {"count": 0, "failed": 1}


def test_capture_retry_on_write_error(client, database, monkeypatch):
    path = database.parent / "inbox" / "pending.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"title":"Synthetic"}', encoding="utf-8")

    def disk_full(_db, _data):
        raise OSError("Simulated disk full")

    with monkeypatch.context() as patch:
        patch.setattr(capture, "create_paper", disk_full)
        assert client.post(ENDPOINT).json() == {"count": 0, "failed": 1}
    assert path.exists()
    assert client.post(ENDPOINT).json() == {"count": 1, "failed": 0}
    assert not path.exists()
