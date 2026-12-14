"""Copy a note to a different revision, retaining a link to the original coordinate snapshot."""

import json

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict

from ..store import NotFound, database
from ..workspace.projects import Key
from .annotation_records import ORIGINS, annotation, insert, visible_annotation
from .models import AnnotationData

router = APIRouter()


class Destination(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version_id: Key
    page: Key


@router.post("/annotations/{key}/copy", status_code=201)
def copy_annotation(key: int, body: Destination) -> dict:
    with database() as db:
        item = visible_annotation(db, key)
        if not item["version_id"] or item["version_id"] == body.version_id:
            raise HTTPException(409, "请选择同一文献的另一份 PDF 版本")
        note = AnnotationData(
            version_id=body.version_id,
            page=body.page,
            kind="note",
            quote=item["quote"],
            text=item["text"],
            color=item["color"],
        )
        target = insert(db, item["reader_id"], note)
        db.execute(
            """INSERT INTO annotation_tags (annotation_id,tag_id)
               SELECT ?,tag_id FROM annotation_tags WHERE annotation_id=?""",
            (target, key),
        )
        # Follow the original snapshot, even if the first annotation has since been edited.
        db.execute(
            """INSERT INTO annotation_origins (annotation_id,source_id,version_id,page,rects)
               SELECT ?,CASE WHEN o.annotation_id IS NULL THEN a.id ELSE o.source_id END,
                      coalesce(o.version_id,a.version_id),coalesce(o.page,a.page),
                      coalesce(o.rects,a.rects)
               FROM annotations a LEFT JOIN annotation_origins o ON o.annotation_id=a.id
               WHERE a.id=?""",
            (target, key),
        )
        return annotation(db, target)


@router.get("/annotations/{key}/origin")
def annotation_origin(key: int) -> dict:
    fields = "SELECT p.id AS paper_id,o.version_id,o.page,o.source_id,o.rects,v.sha256,v.filename "
    with database() as db:
        visible_annotation(db, key)
        src = db.execute(fields + ORIGINS + " AND o.annotation_id=?", (key,)).fetchone()
        if not src:
            raise NotFound("未找到原始批注的 PDF 版本")
        return dict(src) | {"rects": json.loads(src["rects"])}
