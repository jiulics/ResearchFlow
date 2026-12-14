"""A public reference link is optional and separate from an uploaded PDF version."""

import sqlite3
from contextlib import closing

from researchflow.migrations import CURRENT
from researchflow.store import database as workspace

from .test_backup_import import PREVIEW, RESTORE, confirmation, export, upload
from .test_backup_inspection import change

LEGACY = "DROP TABLE paper_pdf_links; PRAGMA user_version=6;"


def test_upgrade_a_v6_library_preserves_source_pages(client, database):
    title = {"title": "Orchard", "url": "https://example.org/orchard"}
    client.post("/api/papers", json=title)
    with closing(sqlite3.connect(database)) as db:
        db.executescript(LEGACY)
    assert client.get("/api/papers/1").json()["url"] == title["url"]
    with workspace() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == CURRENT
        assert db.execute("SELECT COUNT(*) FROM paper_pdf_links").fetchone()[0] == 0


def test_preview_v6_and_verify_a_link_round_trip(client, tmp_path):
    client.post("/api/papers", json={"title": "Orchard"})
    with workspace() as db:
        db.execute("INSERT INTO paper_pdf_links VALUES(1,'https://example.org/orchard.pdf')")
    latest = export(client)
    old = change(tmp_path / "v6.db", latest, LEGACY)
    for content, amount in ((old, 0), (latest, 1)):
        files = upload(content)
        preview = client.post(PREVIEW, files=files)
        assert preview.is_success, preview.text
        assert client.post(RESTORE, files=files, data=confirmation(preview.json())).is_success
        with workspace() as db:
            assert db.execute("SELECT COUNT(*) FROM paper_pdf_links").fetchone()[0] == amount
