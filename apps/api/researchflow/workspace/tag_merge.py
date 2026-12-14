"""A confirmed tag consolidation is one workspace transaction, including note versions."""

import json
from sqlite3 import Connection

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, Field, StrictBool

from ..services import document_history as history
from ..store import database
from .links import now
from .projects import Key
from .tag_redirects import retire
from .tag_usage import OWNERS, TagPlan, preview

router = APIRouter(prefix="/tags/merge")


class Pair(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    source_id: Key
    target_id: Key


class Confirmation(Pair):
    confirmed: StrictBool
    fingerprint: str = Field(pattern="^[a-f0-9]{64}$")


def update_undo_links(db: Connection, source: int, target: int) -> None:
    """A paper unmerge should remove the new tag only if both tags were inherited."""
    query = """SELECT m.keep_id, json_extract(m.snapshot,'$.added.tag'),
                (SELECT json_group_array(tag_id) FROM paper_tags
                 WHERE paper_id=m.keep_id AND tag_id IN (?,?))
             FROM paper_merges m JOIN paper_tags t ON t.paper_id=m.keep_id
             WHERE t.tag_id=?"""
    for keep, added, existing in db.execute(query, (source, target, source)).fetchall():
        inherited = set(json.loads(added))
        if not {source, target} & inherited:
            continue
        remaining = inherited - {source, target}
        if not set(json.loads(existing)) - inherited:
            remaining.add(target)
        db.execute(
            """UPDATE paper_merges SET snapshot=json_set(snapshot,'$.added.tag',json(?))
               WHERE keep_id=?""",
            (json.dumps(sorted(remaining)), keep),
        )


def apply(db: Connection, plan: TagPlan) -> None:
    source, target = plan.source["id"], plan.target["id"]
    update_undo_links(db, source, target)
    stamp = now()
    for owner in OWNERS:
        db.execute(
            f"""UPDATE {owner}s SET updated_at=? WHERE id IN (
                SELECT {owner}_id FROM {owner}_tags WHERE tag_id=?)""",
            (stamp, source),
        )
        db.execute(
            f"""INSERT OR IGNORE INTO {owner}_tags({owner}_id,tag_id)
                SELECT {owner}_id,? FROM {owner}_tags WHERE tag_id=?""",
            (target, source),
        )
    db.executemany("UPDATE smart_collections SET filters=? WHERE id=?", plan.collections)
    for tags, key in plan.documents:
        history.sync(db, key)
        db.execute(
            "UPDATE documents SET tags=?,updated_at=CURRENT_TIMESTAMP WHERE id=?", (tags, key)
        )
        history.sync(db, key)
    retire(db, source, target)


@router.post("/preview")
def inspect_merge(body: Pair) -> dict:
    with database() as db:
        return preview(db, body.source_id, body.target_id).summary()


@router.post("")
def merge_tags(body: Confirmation) -> dict:
    if not body.confirmed:
        raise HTTPException(409, "请核对预览并确认合并标签")
    with database() as db:
        plan = preview(db, body.source_id, body.target_id, applying=True)
        summary = plan.summary()
        if summary["fingerprint"] != body.fingerprint:
            raise HTTPException(409, "标签或关联资料已更新，请重新预览后再合并")
        apply(db, plan)
        return summary
