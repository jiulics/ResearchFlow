"""PDF rectangles and note text always belong to the version originally annotated."""

import json
from sqlite3 import Connection

from fastapi import APIRouter, HTTPException, Response

from ..store import database
from ..workspace.links import now, require, update
from . import annotation_copy, annotation_search
from .annotation_records import annotation, hydrate, insert, set_tags
from .files import version_info
from .models import AnnotationData

router = APIRouter(prefix="/api", tags=["Annotations"])
router.include_router(annotation_search.router)
router.include_router(annotation_copy.router)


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
            """SELECT * FROM annotations WHERE
                (paper_id=? OR paper_id=(SELECT source_id FROM paper_merges WHERE keep_id=?))
                AND version_id IS ?
                          ORDER BY page,id""",
            (paper_id, paper_id, version_id or current),
        )
        return hydrate(db, rows)


@router.post("/papers/{paper_id}/annotations", status_code=201)
def add_annotation(paper_id: int, body: AnnotationData) -> dict:
    with database() as db:
        return annotation(db, insert(db, paper_id, body))


@router.patch("/annotations/{key}")
def edit_annotation(key: int, body: AnnotationData) -> dict:
    values = body.model_dump(exclude_unset=True)
    with database() as db:
        item = annotation(db, key)
        version = item["version_id"]
        if "version_id" in values and body.version_id != version:
            raise HTTPException(409, "批注不能从原始 PDF 版本移到其他版本")
        _check_page(db, item["paper_id"], version, values.get("page", item["page"]))
        if "rects" in values:
            values["rects"] = json.dumps(body.rects)
        if "tag_ids" in values:
            set_tags(db, key, values.pop("tag_ids"))
        update(db, "annotations", key, {**values, "updated_at": now()})
        return annotation(db, key)


@router.delete("/annotations/{key}", status_code=204)
def delete_annotation(key: int) -> Response:
    with database() as db:
        require(db, "annotations", key)
        db.execute("DELETE FROM annotations WHERE id=?", (key,))
    return Response(status_code=204)
