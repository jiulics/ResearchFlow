"""Stateless, read-only previews and explicit reuse of matching library entries."""

import json
from hashlib import sha256
from pathlib import PureWindowsPath
from sqlite3 import Connection

from fastapi import HTTPException, UploadFile

from ..middleware import MAX_CSV_BYTES
from ..store import database
from ..workspace.links import require, update
from .attachment_hints import attachment_names
from .duplicates import title_key
from .files import Document, parse_pdf, read_upload
from .formats import fields, raw_entries
from .merges import active_id
from .models import PaperData
from .papers import PaperMatch, find_duplicate, is_trashed, memberships


def _entry(db: Connection, item: dict) -> dict:
    paper, _ = fields(item)
    key = find_duplicate(db, paper.doi, paper.arxiv_id)
    return {
        **paper.model_dump(include={"title", "doi", "arxiv_id", "year"}),
        "filenames": attachment_names(item),
        "id": key,
        "trashed": key is not None and is_trashed(db, key),
    }


def _pdf_candidates(db: Connection, doc: Document) -> tuple[int | None, list[dict]]:
    # Keep binary contents, author lists and private notes out of the projection.
    versions = db.execute(
        """SELECT paper_id,sha256 FROM paper_versions
            WHERE sha256=? OR filename=? COLLATE NOCASE""",
        (doc.sha256, doc.filename),
    )
    owner = None
    version_ids = set()
    for key, digest in versions:
        active = active_id(db, key)
        if digest == doc.sha256:
            owner = active
        version_ids.add(active)
    titles = {title_key(doc.title), title_key(PureWindowsPath(doc.filename).stem)} - {""}
    db.create_function("normalized_title", 1, title_key)
    rows = db.execute(
        """SELECT p.id,p.title,p.doi,p.arxiv_id,p.year,p.deleted_at IS NOT NULL AS trashed
        FROM papers p WHERE p.id NOT IN (SELECT source_id FROM paper_merges)
        AND (p.id IN (SELECT value FROM json_each(?))
            OR doi COLLATE NOCASE IN (SELECT value FROM json_each(?))
            OR arxiv_id COLLATE NOCASE IN (SELECT value FROM json_each(?))
            OR normalized_title(p.title) IN (SELECT value FROM json_each(?)))""",
        [json.dumps(list(group)) for group in (version_ids, doc.dois, doc.arxiv_ids, titles)],
    )
    return owner, [
        dict(row)
        | {
            "trashed": bool(row["trashed"]),
            "filenames": [doc.filename] if row["id"] in version_ids and row["id"] != owner else [],
        }
        for row in rows
    ]


def preview(file: UploadFile) -> dict:
    if (file.filename or "").lower().endswith(".pdf"):
        doc = parse_pdf(file, preview=True)
        with database() as db:
            owner, candidates = _pdf_candidates(db, doc)
        return {
            "kind": "pdf",
            "sha256": doc.sha256,
            "title": doc.title,
            "dois": doc.dois,
            "arxiv_ids": doc.arxiv_ids,
            "owner_id": owner,
            "candidates": candidates,
        }
    filename, content = read_upload(file, MAX_CSV_BYTES)
    try:
        items = raw_entries(filename, content)
        with database() as db:
            entries = [_entry(db, item) for item in items]
    except (ValueError, TypeError, AttributeError, KeyError, IndexError) as exc:
        raise HTTPException(422, "书目解析失败，请检查文件编码、格式和文献标题") from exc
    return {"kind": "bibliography", "sha256": sha256(content).hexdigest(), "entries": entries}


def parse_targets(value: str | None, count: int) -> dict[int, int]:
    if value is None:
        return {}
    try:
        targets = json.loads(value)
        if not isinstance(targets, dict):
            raise ValueError
        result = {}
        for index, key in targets.items():
            if not index.isdecimal() or str(int(index)) != index or int(index) >= count:
                raise ValueError
            if type(key) is not int or not 1 <= key <= 2**53 - 1:
                raise ValueError
            result[int(index)] = key
        return result
    except ValueError as exc:
        raise HTTPException(422, "书目配对序号或文献编号无效") from exc


def reuse_paper(db: Connection, paper: PaperData, key: int) -> PaperMatch:
    """An explicit pairing can add memberships and missing IDs, never replace personal fields."""
    old = require(db, "papers", key)
    if old["deleted_at"] or active_id(db, key) != key:
        raise HTTPException(409, "文献已被移除或合并，请重新核对")
    known = find_duplicate(db, paper.doi, paper.arxiv_id)
    same_title = title_key(old["title"]) == title_key(paper.title) != ""
    if (known is not None and known != key) or (known is None and not same_title):
        raise HTTPException(409, "文献与选定书目不一致，请重新核对")
    identifiers = {"doi": paper.doi, "arxiv_id": paper.arxiv_id}
    for field, value in identifiers.items():
        if value and old[field] and old[field].casefold() != value.casefold():
            raise HTTPException(409, "文献标识符不一致，请单独保留题录")
    update(db, "papers", key, {k: v for k, v in identifiers.items() if v and not old[k]})
    memberships(db, key, paper.model_dump(), merge=True)
    return PaperMatch(key, True)
