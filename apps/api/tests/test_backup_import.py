"""Exercise portable recovery between synthetic, isolated workspaces."""

import sqlite3
from contextlib import closing
from hashlib import sha256

from researchflow import store
from researchflow.migrations import CURRENT
from researchflow.services import jobs
from researchflow.workspace import backup_import, backup_restore

from .test_translation import paper

BACKUPS = "/api/backups"
PREVIEW = BACKUPS + "/import/preview"
RESTORE = BACKUPS + "/import/restore"


def export(client):
    selected = client.post(BACKUPS).json()
    return client.get(BACKUPS + "/" + selected["name"]).content


def upload(data):
    return {"file": ("portable.sqlite3", data, "application/octet-stream")}


def confirmation(info):
    return {"ticket": info["ticket"], "sha256": info["sha256"], "confirmed": "restore"}


def test_preview_transfer_and_recover_original(client, database, sample_runs, monkeypatch):
    client.post("/api/projects", json={"name": "合成项目", "run_ids": [1, 2]})
    paper(client)
    draft = {"kind": "report", "title": "项目报告", "body": "原稿", "papers": [1], "runs": [2]}
    client.post("/api/documents", json=draft)
    client.put("/api/documents/1", json=draft | {"body": "更新后的稿件"})
    client.post("/api/documents", json=draft | {"kind": "note"})
    with store.database() as db:
        db.execute("""INSERT INTO model_config VALUES
            (1,'https://model.example.invalid/v1','example','术语','old-device-id')""")
    content = export(client)
    other = database.parent / "second-computer" / "workspace.db"
    monkeypatch.setenv("RESEARCHFLOW_DB", str(other))
    result = client.post(PREVIEW, files=upload(content))
    assert result.is_success, result.text
    info = result.json()
    assert not other.exists()
    assert info["version"] == info["current_version"] == CURRENT
    assert info["size"] == len(content) and info["sha256"] == sha256(content).hexdigest()
    assert info["counts"] == {"projects": 1, "papers": 1, "runs": 2, "reports": 1, "notes": 1}
    client.post("/api/projects", json={"name": "原机项目"})
    ready = confirmation(info)
    restored = client.post(RESTORE, files=upload(content), data=ready)
    assert restored.is_success, restored.text
    assert restored.json()["sha256"] == info["sha256"]
    assert client.post(RESTORE, files=upload(content), data=ready).status_code == 409
    assert client.get("/api/projects/1").json()["name"] == "合成项目"
    assert client.get("/api/runs/1").json()["sha256"] == sample_runs[0]["sha256"]
    assert client.get("/api/papers/1/pdf").content.startswith(b"%PDF")
    path = "/api/documents/1/versions"
    assert len(client.get(path).json()) == 2
    assert client.get(path + "/1").json()["document"]["body"] == "原稿"
    assert client.get("/api/model").json()["key_saved"] is False
    assert client.get("/api/model").json()["glossary"] == "术语"
    previous = restored.json()["previous"]["name"]
    assert previous.startswith("restore-")
    assert client.post(f"{BACKUPS}/{previous}/restore").is_success
    assert client.get("/api/projects/1").json()["name"] == "原机项目"
    assert client.get("/api/runs").json() == []


def test_confirmation_binds_file_destination_and_expiry(client, database, monkeypatch):
    content = export(client)
    client.post("/api/projects", json={"name": "保留"})
    replacement = export(client)
    files = upload(content)

    def issue():
        return confirmation(client.post(PREVIEW, files=files).json())

    form = issue()
    assert client.post(RESTORE, files=files, data=form | {"confirmed": "no"}).status_code == 422
    changed = form | {"sha256": sha256(replacement).hexdigest()}
    assert client.post(RESTORE, files=upload(replacement), data=changed).status_code == 409
    assert client.post(RESTORE, files=files, data=form).status_code == 409
    form = issue()
    with monkeypatch.context() as scoped:
        other = database.with_name("other.db")
        scoped.setenv("RESEARCHFLOW_DB", str(other))
        assert client.post(RESTORE, files=files, data=form).status_code == 409
        assert not other.exists()
    monkeypatch.setattr(backup_import, "TICKET_LIFETIME", 0)
    assert client.post(RESTORE, files=files, data=issue()).status_code == 409
    assert client.get("/api/projects/1").json()["name"] == "保留"
    assert len(client.get(BACKUPS).json()) == 2


def test_failure_after_copy_rolls_back(client, monkeypatch):
    files = upload(export(client))
    client.post("/api/projects", json={"name": "恢复点"})
    info = client.post(PREVIEW, files=files).json()
    seen = []
    original = backup_restore.copy

    def interrupted(source, target):
        original(source, target)
        seen.append(target.execute("SELECT count(*) FROM projects").fetchone()[0])
        if len(seen) == 1:
            raise sqlite3.DatabaseError("Simulated post-commit failure")

    monkeypatch.setattr(backup_restore, "copy", interrupted)
    result = client.post(RESTORE, files=files, data=confirmation(info))
    assert result.status_code == 503 and seen == [0, 1]
    assert client.get("/api/projects/1").json()["name"] == "恢复点"


def test_pending_work_prevents_external_restore(client, monkeypatch):
    files = upload(export(client))
    info = client.post(PREVIEW, files=files).json()
    monkeypatch.setitem(jobs.jobs, "synthetic-pending-job", jobs.Work(total=2))
    assert client.post(RESTORE, files=files, data=confirmation(info)).status_code == 409
    assert len(client.get(BACKUPS).json()) == 1


def test_sequence_is_preserved(client, database):
    with store.database() as db:
        db.execute("INSERT INTO documents(id,kind,title,body) VALUES(47,'report','旧稿','')")
        db.execute("DELETE FROM documents")
    files = upload(export(client))
    with closing(sqlite3.connect(database)) as db:
        db.execute("DELETE FROM sqlite_sequence WHERE name='documents'")
        db.commit()
    info = client.post(PREVIEW, files=files).json()
    assert client.post(RESTORE, files=files, data=confirmation(info)).is_success
    created = client.post("/api/documents", json={"kind": "note", "title": "新稿"})
    assert created.json()["id"] == 48


def test_cannot_publish_without_previous_backup(client, monkeypatch):
    files = upload(export(client))
    client.post("/api/projects", json={"name": "保留已有项目"})
    info = client.post(PREVIEW, files=files).json()

    def unavailable(*args):
        raise OSError("Temporary recovery directory unavailable")

    monkeypatch.setattr(backup_restore.snapshots, "backup", unavailable)
    result = client.post(RESTORE, files=files, data=confirmation(info))
    assert result.status_code == 503 and "恢复点" in result.json()["detail"]
    assert client.get("/api/projects/1").json()["name"] == "保留已有项目"
