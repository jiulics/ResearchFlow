"""PDF rectangles and note text always belong to the version originally annotated."""

import json
from sqlite3 import Connection

from fastapi import APIRouter, HTTPException, Response

from ..store import database
from ..workspace.links import now, require, update
from .files import version_info
from .models import AnnotationData

router = APIRouter(prefix="/api", tags=["Annotations"])


def _annotation(db: Connection, key: int) -> dict:
    item = require(db, "annotations", key)
    item["rects"] = json.loads(item["rects"])
    return item


def _check_page(db: Connection, paper_id: int, version: int | None, page: int) -> None:
    if version and page > version_info(db, paper_id, version)["page_count"]:
        raise HTTPException(422, "批注页码超出 PDF 页数")


@router.get("/papers/{paper_id}/annotations")
def annotations(paper_id: int, version_id: int | None = None) -> list[dict]:
    with database() as db:
        current = require(db, "papers", paper_id)["version_id"]
        if version_id is not None:
            version_info(db, paper_id, version_id)
        rows = db.execute(
            """SELECT id FROM annotations WHERE
                (paper_id=? OR paper_id=(SELECT source_id FROM paper_merges WHERE keep_id=?))
                AND version_id IS ?
                          ORDER BY page,id""",
            (paper_id, paper_id, version_id or current),
        )
        return [_annotation(db, row[0]) for row in rows]


@router.post("/papers/{paper_id}/annotations", status_code=201)
def add_annotation(paper_id: int, body: AnnotationData) -> dict:
    values = body.model_dump()
    with database() as db:
        current = require(db, "papers", paper_id)["version_id"]
        version = body.version_id or current
        _check_page(db, paper_id, version, body.page)
        if version:
            paper_id = version_info(db, paper_id, version)["paper_id"]
        values.update(
            paper_id=paper_id, version_id=version, rects=json.dumps(body.rects), created_at=now()
        )
        key = db.execute(
            """INSERT INTO annotations
            (paper_id,version_id,page,kind,text,quote,color,rects,created_at,updated_at)
            VALUES(:paper_id,:version_id,:page,:kind,:text,:quote,:color,:rects,:created_at,:created_at)""",
            values,
        ).lastrowid
        return _annotation(db, key)


@router.patch("/annotations/{key}")
def edit_annotation(key: int, body: AnnotationData) -> dict:
    values = body.model_dump(exclude_unset=True)
    with database() as db:
        item = _annotation(db, key)
        version = item["version_id"]
        if "version_id" in values and body.version_id != version:
            raise HTTPException(409, "批注不能从原始 PDF 版本移到其他版本")
        _check_page(db, item["paper_id"], version, values.get("page", item["page"]))
        if "rects" in values:
            values["rects"] = json.dumps(body.rects)
        update(db, "annotations", key, {**values, "updated_at": now()})
        return _annotation(db, key)


@router.delete("/annotations/{key}", status_code=204)
def delete_annotation(key: int) -> Response:
    with database() as db:
        require(db, "annotations", key)
        db.execute("DELETE FROM annotations WHERE id=?", (key,))
    return Response(status_code=204)
