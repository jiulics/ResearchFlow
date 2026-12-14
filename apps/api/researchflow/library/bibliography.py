"""Zotero-compatible reference exchange, plus opt-in DOI and arXiv queries."""

from hashlib import sha256
from sqlite3 import Connection
from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, Query, Response, UploadFile
from pydantic import BaseModel, ConfigDict

from ..middleware import MAX_CSV_BYTES
from ..store import database
from ..workspace.projects import Key
from .files import check_digest, read_upload
from .filter_sql import matching_ids
from .formats import decode, encode
from .listing import get_papers
from .lookup import lookup
from .organize import Filters
from .pairing import parse_targets, preview, reuse_paper
from .papers import list_papers, upsert_paper

Format = Literal["bibtex", "ris", "json", "csl-json"]


class Export(BaseModel):
    model_config = ConfigDict(extra="forbid")
    filters: Filters
    format: Format = "bibtex"


router = APIRouter(prefix="/api/bibliography", tags=["Bibliography"])
router.post("/preview")(preview)


@router.get("/lookup")
def lookup_metadata(identifier: Annotated[str, Query(min_length=1, max_length=512)]) -> dict:
    return lookup(identifier)


def _tag_id(db: Connection, cache: dict[str, int], name: str) -> int:
    if name not in cache:
        db.execute("INSERT OR IGNORE INTO tags(name,color) VALUES (?,?)", (name, "#2855eb"))
        cache[name] = db.execute("SELECT id FROM tags WHERE name=?", (name,)).fetchone()[0]
    return cache[name]


@router.post("/import", status_code=201)
def import_bibliography(
    file: UploadFile,
    project_id: int | None = Form(None),
    folder_id: int | None = Form(None),
    tag_id: list[Key] | None = Form(None),
    summary: bool = False,
    with_ids: bool = False,
    targets: str | None = Form(None),
    expected_sha256: str | None = Form(None),
) -> dict:
    filename, content = read_upload(file, MAX_CSV_BYTES)
    if expected_sha256 is not None:
        check_digest(sha256(content).hexdigest(), expected_sha256)
    try:
        entries = decode(filename, content)
    except Exception as exc:
        raise HTTPException(422, "书目解析失败，请检查文件编码、格式和文献标题") from exc
    choices = parse_targets(targets, len(entries))
    ids = []
    tag_ids = {}
    count = 0
    with database() as db:
        for index, (entry, tags) in enumerate(entries):
            if project_id is not None:
                entry.project_ids = [project_id]
            if folder_id is not None:
                entry.folder_ids = [folder_id]
            entry.tag_ids = tag_id or []
            match = (
                reuse_paper(db, entry, choices[index])
                if index in choices
                else upsert_paper(db, entry)
            )
            count += int(not match.duplicate)
            ids.append(match.key)
            if tags and not match.trashed:
                db.executemany(
                    "INSERT OR IGNORE INTO paper_tags(paper_id,tag_id) VALUES (?,?)",
                    [(match.key, _tag_id(db, tag_ids, tag)) for tag in tags],
                )
        result = {"imported": count, "duplicates": len(ids) - count}
        if with_ids:
            result["paper_ids"] = ids
        if not summary:
            result["papers"] = get_papers(db, ids)
        return result


@router.post("/export", response_class=Response)
def export_selection(body: Export) -> Response:
    with database() as db:
        papers = get_papers(db, matching_ids(db, body.filters))
        tags = dict(db.execute("SELECT id,name FROM tags"))
    return _export(papers, tags, body.format)


@router.get("/export", response_class=Response)
def export_bibliography(
    format: Format = "bibtex",
    project_id: int | None = None,
    folder_id: int | None = None,
    paper_id: Annotated[list[int] | None, Query()] = None,
) -> Response:
    with database() as db:
        papers = list_papers(db, {"project": project_id, "folder": folder_id}, "", False)
        tags = dict(db.execute("SELECT id,name FROM tags"))
    if paper_id:
        selected = set(paper_id)
        papers = [p for p in papers if p["id"] in selected]
    return _export(papers, tags, format)


def _export(papers: list[dict], tags: dict[int, str], format: Format) -> Response:
    for paper in papers:
        paper["tags"] = [tags[key] for key in paper["tag_ids"]]
    content, suffix = encode(papers, format)
    return Response(
        content.encode("utf-8"),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="researchflow.{suffix}"'},
    )
