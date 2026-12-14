"""Migrate older documents and conversations while keeping restoration transactional."""

import sqlite3
from contextlib import closing

from researchflow.migrations import CURRENT, snapshots


def test_migrate_old_workspace(client, database):
    client.get("/api/documents")
    with closing(sqlite3.connect(database)) as db:
        db.executescript("""
            DROP TABLE document_versions;
            DROP TABLE training_context;
            DROP TABLE analysis_details;
            DROP TABLE plot_styles;
            INSERT INTO documents(kind,title,body) VALUES('note','旧笔记','原文');
            INSERT INTO analyses(question,answer,evidence) VALUES('提问','回答','[]');
            CREATE VIRTUAL TABLE research_index USING fts5(ref UNINDEXED,content);
            PRAGMA user_version=4;
        """)
    (chat,) = client.get("/api/assistant").json()
    assert chat["answer"] == "回答" and chat["details"] == {} and chat["project_id"] is None
    doc = client.get("/api/documents/1").json()
    assert doc["body"] == "原文" and doc["version"] == 1
    backups = client.get("/api/backups").json()
    assert len(backups) == 1 and backups[0]["name"].startswith("upgrade-")
    result = client.post("/api/backups/" + backups[0]["name"] + "/restore")
    assert result.is_success, result.text
    assert client.get("/api/documents/1").json()["body"] == "原文"
    with closing(sqlite3.connect(database)) as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == CURRENT
        assert db.execute("SELECT COUNT(*) FROM plot_styles").fetchone()[0] == 0
        assert not db.execute("SELECT 1 FROM sqlite_master WHERE name='research_index'").fetchone()


def test_corrupt_revision_refuses_restore(client, database):
    payload = {"kind": "note", "title": "旧笔记", "body": "原文"}
    client.post("/api/documents", json=payload)
    backup = client.post("/api/backups").json()
    client.put("/api/documents/1", json=payload | {"body": "正在写的内容"})
    with closing(sqlite3.connect(snapshots.find(database, backup["name"]))) as db:
        db.execute("UPDATE document_versions SET snapshot='{}'")
        db.commit()
    failed = client.post("/api/backups/" + backup["name"] + "/restore")
    assert failed.status_code == 422
    assert client.get("/api/documents/1").json()["body"] == "正在写的内容"
