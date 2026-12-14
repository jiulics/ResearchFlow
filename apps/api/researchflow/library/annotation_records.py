"""Hydrate annotation labels and origin links without reading PDF content blobs."""

import json
from sqlite3 import Connection

from fastapi import HTTPException

from ..store import NotFound
from ..workspace.links import now, require
from .files import version_info
from .models import AnnotationData

VISIBLE = """FROM annotations a
    LEFT JOIN paper_merges merged ON merged.source_id=a.paper_id
    JOIN papers p ON p.id=coalesce(merged.keep_id,a.paper_id)
    WHERE p.deleted_at IS NULL"""
ORIGINS = """FROM annotation_origins o
    JOIN paper_versions v ON v.id=o.version_id
    LEFT JOIN paper_merges m ON m.source_id=v.paper_id
    JOIN papers p ON p.id=coalesce(m.keep_id,v.paper_id)
    WHERE p.deleted_at IS NULL"""


def hydrate(db: Connection, rows) -> list[dict]:
    items = {
        row["id"]: dict(row) | {"rects": json.loads(row["rects"]), "tag_ids": [], "origin": None}
        for row in rows
    }
    if not items:
        return []
    keys = (json.dumps(list(items)),)
    for key, tag in db.execute(
        """SELECT annotation_id,tag_id FROM annotation_tags
        WHERE annotation_id IN (SELECT value FROM json_each(?)) ORDER BY annotation_id,tag_id""",
        keys,
    ):
        items[key]["tag_ids"].append(tag)
    origins = "SELECT o.annotation_id,p.id,o.version_id,o.page " + ORIGINS
    for key, paper, version, page in db.execute(
        origins + " AND o.annotation_id IN (SELECT value FROM json_each(?))", keys
    ):
        items[key]["origin"] = {"paper_id": paper, "version_id": version, "page": page}
    return list(items.values())


def annotation(db: Connection, key: int) -> dict:
    return hydrate(db, [require(db, "annotations", key)])[0]


def visible_annotation(db: Connection, key: int) -> dict:
    row = db.execute("SELECT a.*,p.id AS reader_id " + VISIBLE + " AND a.id=?", (key,)).fetchone()
    if not row:
        raise NotFound("未找到在库文献中的批注")
    return dict(row)


def set_tags(db: Connection, key: int, tags: list[int]) -> None:
    selected = set(tags)
    existing = db.execute(
        "SELECT count(*) FROM tags WHERE id IN (SELECT value FROM json_each(?))",
        (json.dumps(tags),),
    ).fetchone()[0]
    if existing != len(selected):
        raise HTTPException(422, "部分标签不存在，请刷新后选择")
    db.execute("DELETE FROM annotation_tags WHERE annotation_id=?", (key,))
    db.executemany(
        "INSERT INTO annotation_tags (annotation_id,tag_id) VALUES (?,?)",
        [(key, tag) for tag in selected],
    )


def insert(db: Connection, paper_id: int, body: AnnotationData) -> int:
    current = require(db, "papers", paper_id)["version_id"]
    version = body.version_id or current
    if version:
        pdf = version_info(db, paper_id, version)
        if body.page > pdf["page_count"]:
            raise HTTPException(422, "批注页码超出 PDF 页数")
        paper_id = pdf["paper_id"]
    values = body.model_dump(exclude={"tag_ids"})
    values.update(
        paper_id=paper_id, version_id=version, rects=json.dumps(body.rects), created_at=now()
    )
    key = db.execute(
        """INSERT INTO annotations
        (paper_id,version_id,page,kind,text,quote,color,rects,created_at,updated_at)
        VALUES(:paper_id,:version_id,:page,:kind,:text,:quote,:color,:rects,:created_at,:created_at)""",
        values,
    ).lastrowid
    assert key is not None
    if body.tag_ids:
        set_tags(db, key, body.tag_ids)
    return key
