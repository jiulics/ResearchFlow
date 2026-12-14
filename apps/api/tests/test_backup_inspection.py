"""Only application-defined tables and data cross the external backup boundary."""

import json
import sqlite3
from contextlib import closing

import pytest

from researchflow import store
from researchflow.migrations import CURRENT
from researchflow.workspace import backup_transfer
from researchflow.workspace.backup_schema import read_only

from .test_backup_import import BACKUPS, PREVIEW, RESTORE, confirmation, export, upload
from .test_workspace import legacy


def change(path, content, sql):
    path.write_bytes(content)
    with closing(sqlite3.connect(path)) as db:
        db.executescript(sql)
        db.commit()
    return path.read_bytes()


@pytest.mark.parametrize(
    "change_sql",
    [
        "CREATE VIEW extra AS SELECT name FROM projects",
        "CREATE TRIGGER extra AFTER UPDATE ON projects BEGIN SELECT 1; END",
        "CREATE VIRTUAL TABLE extension USING fts5(content)",
        "CREATE TABLE extension(id INTEGER)",
        "CREATE INDEX extra ON projects(name)",
        "ALTER TABLE projects ADD COLUMN spare TEXT",
        "DROP TABLE document_versions",
        "PRAGMA user_version=9999",
        "PRAGMA user_version=-1",
        "INSERT INTO figures(sha,mime,content) VALUES('invalid','image/png',x'00')",
        "INSERT INTO project_runs VALUES(12345,12345)",
        "UPDATE document_versions SET snapshot='{}'",
        "UPDATE documents SET evidence='not valid json'",
        "UPDATE documents SET papers='{}'",
    ],
)
def test_foreign_or_corrupt_backup_does_not_touch_workspace(client, tmp_path, change_sql):
    client.post("/api/documents", json={"kind": "report", "title": "保留"})
    content = export(client)
    incoming = change(tmp_path / "test.db", content, change_sql)
    outcome = client.post(PREVIEW, files=upload(incoming))
    assert outcome.status_code == 422, outcome.text
    assert client.get("/api/documents/1").json()["title"] == "保留"
    assert len(client.get(BACKUPS).json()) == 1


def test_input_is_read_only_and_bounded(client, tmp_path, monkeypatch):
    path = tmp_path / "sample.sqlite3"
    content = export(client)
    path.write_bytes(content)
    with read_only(path) as source, pytest.raises(sqlite3.OperationalError):
        source.execute("DELETE FROM projects")
    assert path.read_bytes() == content
    for payload in [b"", b"not sqlite", content[:1600]]:
        assert client.post(PREVIEW, files=upload(payload)).status_code == 422
    monkeypatch.setattr(backup_transfer, "MAX_FILE_BYTES", len(content) - 1)
    assert client.post(PREVIEW, files=upload(content)).status_code == 413


def test_legacy_experiments_rebuilt_without_migrating_original(client, tmp_path):
    path = tmp_path / "legacy.sqlite3"
    legacy(path)
    content = path.read_bytes()
    files = upload(content)
    info = client.post(PREVIEW, files=files).json()
    assert info["version"] == 0 and info["current_version"] == CURRENT
    assert info["counts"]["runs"] == 1
    assert client.post(RESTORE, files=files, data=confirmation(info)).is_success
    assert client.get("/api/runs/7").json()["rows"][0]["values"] == {"AP": 0.5}
    assert path.read_bytes() == content


@pytest.mark.parametrize("version", [2, 3, 4])
def test_library_and_builtin_transient_index(client, tmp_path, version):
    client.post("/api/papers", json={"title": "保留题名"})
    sql = "ALTER TABLE papers DROP COLUMN favorite;" if version == 2 else ""
    sql += """
    DROP TABLE document_versions;
    DROP TABLE analysis_details;
    DROP TABLE plot_styles;
    DROP TABLE training_context;
    CREATE VIRTUAL TABLE research_index USING fts5(ref UNINDEXED,content,tokenize='unicode61');
    """
    sql += f"PRAGMA user_version={version};"
    files = upload(change(tmp_path / "older.db", export(client), sql))
    info = client.post(PREVIEW, files=files)
    assert info.status_code == 200, info.text
    assert info.json()["version"] == version
    assert client.post(RESTORE, files=files, data=confirmation(info.json())).is_success
    restored = client.get("/api/papers/1").json()
    assert restored["title"] == "保留题名" and not restored["favorite"]


def test_inconsistent_metrics_are_rejected(client, sample_runs, tmp_path):
    exported = export(client)
    changed = change(
        tmp_path / "changed.db", exported, "UPDATE observations SET readings='[]' WHERE run_id=1"
    )
    assert client.post(PREVIEW, files=upload(changed)).status_code == 422
    assert len(client.get("/api/runs").json()) == len(sample_runs)


def test_training_history_is_data_and_keeps_the_template_contract(client, tmp_path):
    payload = {"name": "Synthetic", "host": "example.invalid", "username": "demo"}
    assert client.post("/api/servers", json=payload).is_success
    with store.database() as db:
        db.execute(
            """INSERT INTO training_jobs
            (id,server_id,name,template,argv,files,directory,state,created_at,updated_at)
            VALUES('job',1,'Synthetic','yolo',?,'{}','/example','succeeded','2026','2026')""",
            (json.dumps(["yolo", "detect", "train", "epochs=5"]),),
        )
    archive = export(client)
    assert client.post(PREVIEW, files=upload(archive)).is_success
    changed = change(
        tmp_path / "changed.db",
        archive,
        """UPDATE training_jobs SET argv='["other","detect","train"]'""",
    )
    assert client.post(PREVIEW, files=upload(changed)).status_code == 422
