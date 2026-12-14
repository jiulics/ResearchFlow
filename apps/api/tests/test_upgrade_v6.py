"""Read-only watches get separate tables whether opening a v5 workspace or importing it."""

import sqlite3
from contextlib import closing

from researchflow.migrations import CURRENT, snapshots
from researchflow.store import database as workspace

from .test_backup_import import PREVIEW, RESTORE, confirmation, export, upload
from .test_backup_inspection import change

LEGACY = """
DROP TABLE external_samples;
DROP TABLE external_watches;
DROP TABLE project_jobs;
DROP TABLE project_plots;
DROP TABLE reading_positions;
DROP TABLE annotation_tags;
DROP TABLE annotation_origins;
DROP TABLE paper_pdf_links;
PRAGMA user_version=5;
"""


def test_watch_upgrade_preserves_runs_and_takes_a_v5_snapshot(client, database, sample_runs):
    before = client.get("/api/runs").json()
    with closing(sqlite3.connect(database)) as db:
        db.executescript(LEGACY)
    assert client.get("/api/runs").json() == before
    with workspace() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == CURRENT
        assert db.execute("SELECT * FROM external_watches").fetchall() == []
        assert db.execute("SELECT * FROM external_samples").fetchall() == []
    (snapshot,) = client.get("/api/backups").json()
    with closing(sqlite3.connect(snapshots.find(database, snapshot["name"]))) as saved:
        assert saved.execute("PRAGMA user_version").fetchone()[0] == 5
        assert saved.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 2


def test_portable_v5_and_incomplete_v6_are_distinct(client, tmp_path):
    client.post("/api/projects", json={"name": "保留跨版本项目"})
    data = export(client)
    incomplete = change(tmp_path / "partial.db", data, "DROP TABLE external_samples;")
    assert client.post(PREVIEW, files=upload(incomplete)).status_code == 422
    files = upload(change(tmp_path / "v5.db", data, LEGACY))
    check = client.post(PREVIEW, files=files)
    assert check.is_success, check.text
    assert check.json()["version"] == 5
    assert client.post(RESTORE, files=files, data=confirmation(check.json())).is_success
    assert client.get("/api/projects/1").json()["name"] == "保留跨版本项目"
    with workspace() as db:
        assert db.execute("SELECT COUNT(*) FROM external_samples").fetchone()[0] == 0
