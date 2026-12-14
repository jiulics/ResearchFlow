"""Identify the editor context and compare the latest saved translation before writing."""

import json
from hashlib import sha256

from fastapi import HTTPException

from . import glossary, model
from .database import workspace
from .paragraphs import as_text
from .reading import document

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


def different_source(original, ocr):
    if ocr is None or original == ocr:
        return False
    # Paragraph translation joins OCR blocks with precisely one blank line.
    blocks = as_text(ocr, "ocr")["items"]
    return original != "\n\n".join(block["original"] for block in blocks)


def editable(row, context, ocr):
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
        "source_changed": different_source(row["original"], ocr),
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
        ocr = dict(
            db.execute("SELECT page,body FROM paper_text WHERE sha=? AND ocr=1", (doc["sha256"],))
        )
        return [editable(row, context, ocr.get(row["page"])) for row in rows]


def check_revision(db, doc, page, data):
    record = db.execute(
        RECENT + " AND page=?" + NEWEST + " LIMIT 1",
        (doc["sha256"], data.language, page),
    ).fetchone()
    if not record or record["fingerprint"] != data.fingerprint:
        raise HTTPException(409, "本页译文已被替换，请重新核对。")
    ocr = db.execute(
        "SELECT body FROM paper_text WHERE sha=? AND page=? AND ocr=1", (doc["sha256"], page)
    ).fetchone()
    current = editable(record, context_id(doc, data.project_id), ocr[0] if ocr else None)
    if current["source_changed"]:
        raise HTTPException(409, "原文已更新，请先重译本页。")
    if current["revision"] != data.expected_revision:
        raise HTTPException(409, "译文或翻译设置已更新，请核对后再保存。")


def save_revision(paper_id, version_id, page, data):
    # Read the selected file and compare its last revision under the same workspace lock.
    with workspace() as db:
        doc = document(paper_id, version_id)
        if data.expected_revision is not None:
            check_revision(db, doc, page, data)
        result = db.execute(
            """UPDATE translations SET translated=?,updated_at=CURRENT_TIMESTAMP
            WHERE sha=? AND page=? AND fingerprint=? AND language=?""",
            (data.translated, doc["sha256"], page, data.fingerprint, data.language),
        )
        if not result.rowcount:
            raise HTTPException(404, "译文不存在")
    return {"ok": True}
