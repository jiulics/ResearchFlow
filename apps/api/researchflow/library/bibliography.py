"""Zotero-compatible reference exchange, plus opt-in DOI and arXiv queries."""

from typing import Annotated, Literal

from fastapi import APIRouter, Form, HTTPException, Query, Response, UploadFile

from ..middleware import MAX_CSV_BYTES
from ..store import database
from ..workspace.links import associate
from .files import read_upload
from .formats import decode, encode
from .lookup import lookup
from .papers import create_paper, get_paper, list_papers

router = APIRouter(prefix="/api/bibliography", tags=["Bibliography"])


@router.get("/lookup")
def lookup_metadata(identifier: Annotated[str, Query(min_length=1, max_length=512)]) -> dict:
    return lookup(identifier)


@router.post("/import", status_code=201)
def import_bibliography(
    file: UploadFile, project_id: int | None = Form(None), folder_id: int | None = Form(None)
) -> dict:
    filename, content = read_upload(file, MAX_CSV_BYTES)
    try:
        entries = decode(filename, content)
    except Exception as exc:
        raise HTTPException(422, "书目解析失败，请检查文件编码、格式和文献标题") from exc
    papers = []
    count = 0
    with database() as db:
        for entry, tags in entries:
            if project_id is not None:
                entry.project_ids = [project_id]
            if folder_id is not None:
                entry.folder_ids = [folder_id]
            paper = create_paper(db, entry)
            count += int(not paper["duplicate"])
            for tag in tags:
                db.execute("INSERT OR IGNORE INTO tags(name,color) VALUES (?,?)", (tag, "#2855eb"))
                tag_id = db.execute("SELECT id FROM tags WHERE name=?", (tag,)).fetchone()[0]
                associate(db, "paper", paper["id"], "tag", [tag_id], merge=True)
            papers.append(get_paper(db, paper["id"]))
    return {"imported": count, "duplicates": len(papers) - count, "papers": papers}


@router.get("/export", response_class=Response)
def export_bibliography(
    format: Literal["bibtex", "ris", "json", "csl-json"] = "bibtex",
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
    for paper in papers:
        paper["tags"] = [tags[key] for key in paper["tag_ids"]]
    content, suffix = encode(papers, format)
    return Response(
        content.encode("utf-8"),
        media_type="application/octet-stream",
        headers={"Content-Disposition": f'attachment; filename="researchflow.{suffix}"'},
    )
