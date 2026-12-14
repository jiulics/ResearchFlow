"""Transactional upgrades and recovery against disposable old-format files."""

import sqlite3
from contextlib import closing
from hashlib import sha256

import pytest

from researchflow import store
from researchflow.migrations import CURRENT, experiments, library, snapshots

from .helpers import upload


def legacy(path):
    path.parent.mkdir(exist_ok=True)
    raw = b"epoch,AP\n0,0.5"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(experiments.SCHEMA)
        db.execute(
            """INSERT INTO runs(id,name,filename,sha256,created_at,row_count,metrics,content,raw_header)
        VALUES(7,'example','results.csv',?,'2025',1,'["AP"]',?,'epoch,AP')""",
            (sha256(raw).hexdigest(), raw),
        )
        db.execute("INSERT INTO observations VALUES (7,0,2,'0,0.5','[0.5]')")
        db.commit()


def test_upgrade_checked_old_file(client, database):
    legacy(database)
    rows = client.get("/api/runs/7").json()["rows"]
    assert rows == [{"line": 2, "epoch": 0, "values": {"AP": 0.5}}]
    assert client.get("/api/projects").json() == []
    backups = client.get("/api/backups").json()
    assert len(backups) == 1 and backups[0]["name"].startswith("upgrade-")
    with store.database() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == CURRENT
    client.delete("/api/runs/7")
    result = client.post("/api/backups/" + backups[0]["name"] + "/restore")
    assert result.status_code == 200, result.text
    assert client.get("/api/runs/7").json()["rows"] == rows


def test_ddl_failure_rolls_back(monkeypatch, database):
    legacy(database)

    def fail(op):
        op.execute("CREATE TABLE interrupted(id INTEGER)")
        raise RuntimeError("synthetic migration failure")

    monkeypatch.setattr(library, "upgrade", fail)
    with pytest.raises(RuntimeError), store.database():
        pass
    with closing(sqlite3.connect(database)) as db:
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='interrupted'").fetchone()
        assert db.execute("PRAGMA user_version").fetchone()[0] == 0
        assert db.execute("SELECT id FROM runs").fetchone()[0] == 7


def test_invalid_snapshot_rejected_before_upgrade(database):
    legacy(database)
    with closing(sqlite3.connect(database)) as db:
        db.execute("UPDATE runs SET content=x'00'")
        db.commit()
    with pytest.raises(ValueError, match="校验失败"), store.database():
        pass


def test_manual_snapshot_and_bad_backup(client, database):
    project = client.post("/api/projects", json={"name": "研究"}).json()
    backup = client.post("/api/backups")
    assert backup.status_code == 201, backup.text
    path = "/api/backups/" + backup.json()["name"]
    assert client.get(path).content.startswith(b"SQLite format 3")
    client.patch("/api/projects/1", json={"name": "改过"})
    assert client.post(path + "/restore").status_code == 200
    assert client.get("/api/projects/1").json() == project
    snapshots.find(database, backup.json()["name"]).write_bytes(b"not a database")
    assert client.post(path + "/restore").status_code == 422
    assert client.get("/api/projects/1").json() == project
    assert client.post("/api/backups/foo/restore").status_code == 404


def test_hierarchy_and_project_associations(client):
    tag = client.post("/api/tags", json={"name": "ML"}).json()
    assert client.post("/api/tags", json={"name": "ml"}).status_code == 409
    root = client.post("/api/folders", json={"name": "公共"}).json()
    sub = client.post("/api/folders", json={"name": "子", "parent_id": root["id"]}).json()
    assert client.patch("/api/folders/1", json={"parent_id": sub["id"]}).status_code == 422
    run = upload(client, b"epoch,ap\n1,0.5").json()
    project = client.post(
        "/api/projects", json={"name": " ML ", "tag_ids": [tag["id"]], "run_ids": [run["id"]]}
    ).json()
    assert project["name"] == "ML" and project["tag_ids"] == [1] and project["run_ids"] == [1]
    assert client.patch("/api/projects/1", json={"archived": True}).json()["archived"]
    assert client.patch("/api/projects/1", json={"run_ids": [123]}).status_code == 422
    assert client.get("/api/projects/1").json()["run_ids"] == [1]
    assert client.delete("/api/projects/1").status_code == 204
    assert client.get("/api/projects").json() == []
    assert len(client.get("/api/projects?trash=true").json()) == 1
    assert client.post("/api/projects/1/restore").json()["name"] == "ML"
    assert client.delete("/api/tags/1").status_code == 204
    assert client.delete("/api/folders/1").status_code == 204
    assert client.get("/api/folders").json()[0]["parent_id"] is None
    assert client.get("/api/projects/1").json()["tag_ids"] == []


def test_v2_upgrade_preserves_custom_tables_and_previous_backups(client, database):
    client.post("/api/papers", json={"title": "Existing"})
    with closing(sqlite3.connect(database)) as db:
        db.execute("ALTER TABLE papers DROP COLUMN favorite")
        db.execute("CREATE TABLE local_extensions(data INTEGER)")
        db.execute("INSERT INTO local_extensions VALUES(27)")
        db.execute("PRAGMA user_version=2")
        db.commit()
    old = client.get("/api/papers/1").json()
    assert old["favorite"] is False
    assert client.patch("/api/papers/1", json={"favorite": True}).json()["favorite"] is True
    assert client.get("/api/papers?favorite=true").json()[0]["title"] == "Existing"
    backup = client.get("/api/backups").json()[0]["name"]
    assert client.post(f"/api/backups/{backup}/restore").status_code == 200
    assert not client.get("/api/papers/1").json()["favorite"]
    with store.database() as db:
        assert db.execute("SELECT data FROM local_extensions").fetchone()[0] == 27
