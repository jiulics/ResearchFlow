"""Page-local optimistic checks around a model call. Never hold the workspace during inference."""

import json
from dataclasses import dataclass
from hashlib import sha256
from sqlite3 import Connection, Row

from fastapi import HTTPException

from .page_edits import check_pdf
from .translation_revisions import NEWEST
from .translation_sources import matches, native_words, paragraph_text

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


def matching_paragraph(state: PageState, text: str, cfg: dict, native) -> bool:
    if not state.latest:
        return False
    original = state.latest["original"]
    if state.latest["fingerprint"] != digest(original, cfg, True):
        return False
    return matches(original, text, bool(state.source and state.source["ocr"]), native)


def snapshot(
    db: Connection, doc: dict, key: PageKey, text: str, paragraphs: bool, native=None
) -> PageState:
    sha, page, fingerprint, language = key
    check_pdf(db, doc, page)
    source = db.execute(
        "SELECT rowid,body,ocr FROM paper_text WHERE sha=? AND page=?", (sha, page)
    ).fetchone()
    if paragraphs and not (source and source["ocr"]):
        # OCR may have reverted to native between selecting the text and dispatching it.
        if (
            source
            and native
            and native_words(text) != native_words(source["body"])
            and text != native()
        ):
            raise HTTPException(409, f"第 {page} 页原文已更新，请核对后重新翻译。")
        # Loading native page text later must not invalidate a paragraph from the same PDF.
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
    db: Connection, state: PageState, key: PageKey, text: str, cfg: dict, paragraphs: bool, native
) -> bool:
    """On OCR rollback, prefer the newest compatible stored correction over fresh model text."""
    if not state.latest:
        return False
    body = state.source["body"] if state.source else text
    ocr = bool(state.source and state.source["ocr"])
    if matches(state.latest["original"], body, ocr, native):
        return False
    sha, page, _, language = key
    choices = [state.target] if state.target and state.target["original"] == text else []
    if not paragraphs:
        original = paragraph_text(body) if ocr else native()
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
