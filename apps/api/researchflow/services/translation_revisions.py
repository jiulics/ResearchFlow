"""Identify the editor context and compare the latest saved translation before writing."""

import json
from functools import partial
from hashlib import sha256

from fastapi import HTTPException

from . import glossary, model
from .database import workspace
from .page_edits import cached_text, check_pdf
from .reading import document
from .translation_sources import NativePages, matches

RECENT = "SELECT * FROM translations WHERE sha=? AND language=?"
NEWEST = " ORDER BY updated_at DESC, rowid DESC"


def token(*parts):
    return sha256(json.dumps(parts, ensure_ascii=False).encode()).hexdigest()


def context_id(doc, project_id):
    cfg = glossary.apply(model.config(), doc["paper_id"], project_id)
    return token(
        doc["paper_id"],
        doc["id"],
        doc["sha256"],
        project_id,
        cfg["url"],
        cfg["model"],
        cfg["glossary"],
    )


def source_changed(row, source, layouts):
    native = partial(layouts.paragraphs, row["page"])
    return source is not None and not matches(
        row["original"], source["body"], bool(source["ocr"]), native
    )


def editable(row, context, source, layouts):
    # Loading an unchanged native page into the text cache must not invalidate an open draft.
    ocr = source["body"] if source and source["ocr"] else None
    revision = token(
        context,
        row["page"],
        row["language"],
        row["fingerprint"],
        row["original"],
        row["translated"],
        row["updated_at"],
        ocr,
    )
    return {
        **row,
        "context_id": context,
        "revision": revision,
        "source_changed": source_changed(row, source, layouts),
    }


def latest(doc, language, *, editing=False, project_id=None):
    with workspace() as db:
        args = (doc["sha256"], language)
        unique = {}
        for row in db.execute(RECENT + NEWEST, args):
            unique.setdefault(row["page"], row)
        rows = [dict(unique[k]) for k in sorted(unique)]
        if not editing or not rows:
            return rows
        context = context_id(doc, project_id)
        layouts = NativePages(doc)
        return [editable(row, context, cached_text(db, doc, row["page"]), layouts) for row in rows]


def check_revision(db, doc, page, data):
    args = (doc["sha256"], data.language, page)
    source = cached_text(db, doc, page)
    layouts = NativePages(doc)
    if data.expected_revision is None:
        # Legacy clients identify an exact translation but cannot compare edit revisions.
        record = db.execute(
            RECENT + " AND page=? AND fingerprint=?", (*args, data.fingerprint)
        ).fetchone()
        if not record:
            raise HTTPException(404, "译文不存在")
        if source_changed(record, source, layouts):
            raise HTTPException(409, "原文已更新，请先重译本页。")
        return
    record = db.execute(RECENT + " AND page=?" + NEWEST + " LIMIT 1", args).fetchone()
    if not record or record["fingerprint"] != data.fingerprint:
        raise HTTPException(409, "本页译文已被替换，请重新核对。")
    current = editable(record, context_id(doc, data.project_id), source, layouts)
    if current["source_changed"]:
        raise HTTPException(409, "原文已更新，请先重译本页。")
    if current["revision"] != data.expected_revision:
        raise HTTPException(409, "译文或翻译设置已更新，请核对后再保存。")


def save_revision(paper_id, version_id, page, data):
    # Read the selected file and compare its last revision under the same workspace lock.
    with workspace() as db:
        doc = document(paper_id, version_id)
        check_pdf(db, doc, page)
        check_revision(db, doc, page, data)
        result = db.execute(
            """UPDATE translations SET translated=?,updated_at=CURRENT_TIMESTAMP
            WHERE sha=? AND page=? AND fingerprint=? AND language=?""",
            (data.translated, doc["sha256"], page, data.fingerprint, data.language),
        )
        if not result.rowcount:
            raise HTTPException(404, "译文不存在")
    return {"ok": True}
