"""Append-only revisions. Restoring an old document resolves retired tag IDs."""

import json
import sqlite3
from hashlib import sha256

from fastapi import HTTPException

from ..store import NotFound
from ..workspace.tag_redirects import resolve
from .document_sources import capture, collect

LINKS = ("papers", "runs", "tags", "evidence")
FIELDS = ("kind", "title", "body", "project_id", *LINKS)
METADATA = "document_id,version,title,created_at,source_version,sha256"
QUERY = """SELECT d.*,COALESCE((SELECT MAX(v.version) FROM document_versions v
            WHERE v.document_id=d.id),1) AS version FROM documents d"""


def ensure_document_history(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS document_versions(
        document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
        version INTEGER NOT NULL,
        created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
        title TEXT NOT NULL,
        source_version INTEGER,
        sha256 TEXT NOT NULL,
        snapshot TEXT NOT NULL,
        PRIMARY KEY(document_id,version)
    ) WITHOUT ROWID""")


def decode(row: sqlite3.Row | None) -> dict:
    if row is None:
        raise NotFound("未找到该文档")
    return dict(row) | {k: json.loads(row[k] or "[]") for k in LINKS}


def current(db: sqlite3.Connection, key: int) -> dict:
    return decode(db.execute(QUERY + " WHERE d.id=?", (key,)).fetchone())


def serialize(data: dict) -> str:
    return json.dumps(data, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def read_snapshot(row: sqlite3.Row) -> dict:
    payload = row["snapshot"]
    if not isinstance(payload, str) or sha256(payload.encode()).hexdigest() != row["sha256"]:
        raise HTTPException(409, "这份历史记录的内容与校验值不一致，请检查工作库备份。")
    return json.loads(payload)


def append(db: sqlite3.Connection, key: int, snapshot: dict, origin: int | None = None) -> int:
    payload = serialize(snapshot)
    digest = sha256(payload.encode()).hexdigest()
    title = snapshot["document"]["title"]
    version = db.execute(
        "SELECT COALESCE(MAX(version),0)+1 FROM document_versions WHERE document_id=?", (key,)
    ).fetchone()[0]
    db.execute(
        """INSERT INTO document_versions(document_id,version,title,source_version,sha256,snapshot)
           VALUES(?,?,?,?,?,?)""",
        (key, version, title, origin, digest, payload),
    )
    return version


def sync(db: sqlite3.Connection, key: int) -> dict:
    """Record pre-upgrade drafts or implicit changes from a merge before replacing a document."""
    doc = current(db, key)
    data = {k: doc[k] for k in FIELDS}
    previous = db.execute(
        "SELECT * FROM document_versions WHERE document_id=? AND version=?",
        (key, doc["version"]),
    ).fetchone()
    if not previous or read_snapshot(previous)["document"] != data:
        doc["version"] = append(db, key, {"document": data, "sources": capture(db, data)})
    return doc


def expect_version(db: sqlite3.Connection, key: int, expected: int | None) -> dict:
    latest = sync(db, key)
    if expected is not None and latest["version"] != expected:
        raise HTTPException(409, "文档已更新，请先保留当前修改，重新打开最新版本后再操作。")
    return latest


def versions(db: sqlite3.Connection, key: int) -> list[dict]:
    sync(db, key)
    query = f"SELECT {METADATA} FROM document_versions WHERE document_id=? ORDER BY version DESC"
    return [dict(row) for row in db.execute(query, (key,))]


def version(db: sqlite3.Connection, key: int, number: int) -> dict:
    if (
        number == 1
        and db.execute(
            "SELECT 1 FROM document_versions WHERE document_id=? LIMIT 1", (key,)
        ).fetchone()
        is None
    ):
        sync(db, key)
    row = db.execute(
        f"SELECT {METADATA},snapshot FROM document_versions WHERE document_id=? AND version=?",
        (key, number),
    ).fetchone()
    if not row:
        raise NotFound("未找到该文档版本")
    return {k: row[k] for k in row.keys() if k != "snapshot"} | read_snapshot(row)


def write(db: sqlite3.Connection, key: int | None, draft: dict) -> int:
    if draft["tags"]:
        draft = draft | {"tags": resolve(db, draft["tags"])}
    values = {k: serialize(v) if k in LINKS else v for k, v in draft.items()}
    if key is None:
        return db.execute(
            """INSERT INTO documents(kind,title,body,project_id,papers,runs,tags,evidence)
            VALUES(:kind,:title,:body,:project_id,:papers,:runs,:tags,:evidence)""",
            values,
        ).lastrowid
    db.execute(
        """UPDATE documents SET kind=:kind,title=:title,body=:body,
        project_id=:project_id,papers=:papers,runs=:runs,tags=:tags,evidence=:evidence,
        updated_at=CURRENT_TIMESTAMP WHERE id=:id""",
        values | {"id": key},
    )
    return key


def restore(db: sqlite3.Connection, key: int, number: int, expected: int) -> dict:
    latest = expect_version(db, key, expected)
    if number == expected and resolve(db, latest["tags"]) == latest["tags"]:
        return latest
    item = version(db, key, number)
    tags = resolve(db, item["document"]["tags"])
    if tags != item["document"]["tags"]:
        item["document"]["tags"] = tags
        item["sources"]["tags"] = collect(
            db, "SELECT id,name FROM tags WHERE id IN (SELECT value FROM json_each(?))", tags
        )
    write(db, key, item["document"])
    snapshot = {"document": item["document"], "sources": item["sources"]}
    append(db, key, snapshot, number)
    return current(db, key)
