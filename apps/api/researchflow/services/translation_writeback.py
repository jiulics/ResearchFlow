"""Page-local optimistic checks around a model call. Never hold the workspace during inference."""

import json
from dataclasses import dataclass
from hashlib import sha256
from sqlite3 import Connection, Row

from fastapi import HTTPException

from .paragraphs import as_text
from .translation_revisions import NEWEST, different_source

PageKey = tuple[str, int, str, str]
LOOKUP = "SELECT rowid,* FROM translations WHERE sha=? AND page=? AND language=?"
WRITE = """INSERT OR REPLACE INTO translations
           (sha,page,fingerprint,language,original,translated,updated_at)
           VALUES(?,?,?,?,?,?,CURRENT_TIMESTAMP)"""


@dataclass(frozen=True)
class PageState:
    source: Row | None
    latest: Row | None
    target: Row | None


def digest(text: str, cfg: dict, paragraph_mode: bool) -> str:
    params = [cfg[key] for key in ("url", "model", "glossary")] + [text]
    if paragraph_mode:
        params.append("paragraphs")
    return sha256(json.dumps(params).encode()).hexdigest()


def check_pdf(db: Connection, doc: dict, page: int) -> None:
    # The reader may deliberately be open on an older version or a merged paper's PDF.
    valid = db.execute(
        """SELECT 1 FROM papers p LEFT JOIN paper_merges m ON m.keep_id=p.id
           JOIN paper_versions v ON v.paper_id IN (p.id,m.source_id)
           WHERE p.id=? AND p.deleted_at IS NULL AND v.id=? AND v.sha256=?
           AND v.page_count>=?""",
        (doc["paper_id"], doc["id"], doc["sha256"], page),
    ).fetchone()
    if not valid:
        raise HTTPException(409, f"第 {page} 页所属的 PDF 已移除或变更，请重新打开文献。")


def paragraph_text(ocr: str) -> str:
    return "\n\n".join(item["original"] for item in as_text(ocr, "ocr")["items"])


def matching_paragraph(state: PageState, text: str, cfg: dict) -> bool:
    if not state.latest:
        return False
    original = state.latest["original"]
    if state.latest["fingerprint"] != digest(original, cfg, True):
        return False
    if state.source and state.source["ocr"]:
        return not different_source(original, state.source["body"])
    # Native PDF layout and page extraction can split the same words differently.
    return "".join(original.split()) == "".join(text.split())


def snapshot(db: Connection, doc: dict, key: PageKey, text: str, paragraphs: bool) -> PageState:
    sha, page, fingerprint, language = key
    check_pdf(db, doc, page)
    source = db.execute(
        "SELECT rowid,body,ocr FROM paper_text WHERE sha=? AND page=?", (sha, page)
    ).fetchone()
    if paragraphs and not (source and source["ocr"]):
        # Native paragraphs come from the immutable PDF, independently of the page-text cache.
        source = None
    elif not source or (paragraph_text(source["body"]) if paragraphs else source["body"]) != text:
        raise HTTPException(409, f"第 {page} 页原文已更新，请核对后重新翻译。")
    args = (sha, page, language)
    latest = db.execute(LOOKUP + NEWEST + " LIMIT 1", args).fetchone()
    target = latest
    if latest and latest["fingerprint"] != fingerprint:
        target = db.execute(LOOKUP + " AND fingerprint=?", (*args, fingerprint)).fetchone()
    return PageState(source, latest, target)


def reactivate(
    db: Connection, state: PageState, key: PageKey, text: str, cfg: dict, paragraphs: bool
) -> bool:
    """On OCR rollback, prefer the newest compatible stored correction over fresh model text."""
    if not state.latest or not state.source or not state.source["ocr"]:
        return False
    ocr = state.source["body"]
    if not different_source(state.latest["original"], ocr):
        return False
    sha, page, _, language = key
    choices = [state.target] if state.target and state.target["original"] == text else []
    if not paragraphs:
        original = paragraph_text(ocr)
        aligned = db.execute(
            LOOKUP + " AND fingerprint=? AND original=?",
            (sha, page, language, digest(original, cfg, True), original),
        ).fetchone()
        if aligned:
            choices.append(aligned)
    if not choices:
        return False
    saved = max(choices, key=lambda row: (row["updated_at"], row["rowid"]))
    # The new rowid breaks same-second timestamp ties using the reader's existing sort.
    db.execute(
        WRITE, (sha, page, saved["fingerprint"], language, saved["original"], saved["translated"])
    )
    return True


def save(
    db: Connection,
    doc: dict,
    key: PageKey,
    text: str,
    paragraphs: bool,
    before: PageState,
    result: str,
) -> None:
    current = snapshot(db, doc, key, text, paragraphs)
    if current.source != before.source:
        raise HTTPException(409, f"第 {key[1]} 页原文已更新，请核对后重新翻译。")
    if current.latest != before.latest or current.target != before.target:
        raise HTTPException(409, f"第 {key[1]} 页译文已更新，已保留最新校订，请刷新核对。")
    db.execute(WRITE, (*key, text, result))
