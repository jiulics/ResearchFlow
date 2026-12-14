"""Reference metadata, soft deletion, PDF uploads and original downloads."""

from urllib.parse import quote

from fastapi import APIRouter, Form, HTTPException, Response, UploadFile

from ..store import database
from ..workspace.links import associate, now, require, update
from ..workspace.projects import Key
from . import fulltext, organize, search
from .files import add_version, check_digest, get_pdf, parse_pdf, version_info
from .merges import active_id, undo
from .models import PaperData, PaperEdit
from .papers import create_paper, edit_paper, get_paper, is_trashed, list_papers, upsert_paper

router = APIRouter(prefix="/api/papers", tags=["Literature"])
router.include_router(organize.router)
router.include_router(search.router)
router.include_router(fulltext.router)


@router.get("")
def papers(
    project_id: int | None = None,
    folder_id: int | None = None,
    tag_id: int | None = None,
    run_id: int | None = None,
    q: str = "",
    trash: bool = False,
    favorite: bool | None = None,
) -> list[dict]:
    filters = {"project": project_id, "folder": folder_id, "tag": tag_id, "run": run_id}
    with database() as db:
        items = list_papers(db, filters, q, trash)
        return items if favorite is None else [p for p in items if p["favorite"] == favorite]


@router.post("", status_code=201)
def create(body: PaperData) -> dict:
    with database() as db:
        return create_paper(db, body)


@router.post("/import", status_code=201)
def import_pdf(
    file: UploadFile,
    project_id: int | None = Form(None),
    folder_id: int | None = Form(None),
    title: str | None = Form(None, max_length=500),
    tag_id: list[Key] | None = Form(None),
    paper_id: Key | None = Form(None),
    expected_sha256: str | None = Form(None),
) -> dict:
    doc = parse_pdf(file)
    check_digest(doc.sha256, expected_sha256)
    with database() as db:
        duplicate = db.execute(
            "SELECT paper_id FROM paper_versions WHERE sha256=?", (doc.sha256,)
        ).fetchone()
        if paper_id is not None:
            if require(db, "papers", paper_id)["deleted_at"]:
                raise HTTPException(409, "请先恢复回收站中的文献，再添加 PDF")
            key = paper_id
            add_version(db, key, doc)
        elif duplicate:
            key = active_id(db, duplicate[0])
            if is_trashed(db, key):
                return {**get_paper(db, key), "duplicate": True}
        else:
            match = upsert_paper(
                db, PaperData(title=(title or "").strip() or doc.title, authors=doc.authors)
            )
            key = match.key
            add_version(db, key, doc)
        if project_id is not None:
            associate(db, "paper", key, "project", [project_id], merge=True)
        if folder_id is not None:
            associate(db, "paper", key, "folder", [folder_id], merge=True)
        if tag_id:
            associate(db, "paper", key, "tag", tag_id, merge=True)
        return {**get_paper(db, key), "duplicate": bool(duplicate)}


@router.get("/{key}")
def get(key: int) -> dict:
    with database() as db:
        return get_paper(db, key)


@router.patch("/{key}")
def edit(key: int, body: PaperEdit) -> dict:
    with database() as db:
        return edit_paper(db, key, body)


@router.post("/{key}/versions", status_code=201)
def new_version(key: int, file: UploadFile) -> dict:
    doc = parse_pdf(file)
    with database() as db:
        require(db, "papers", key)
        add_version(db, key, doc)
        return get_paper(db, key)


@router.get(
    "/{key}/pdf", response_class=Response, responses={200: {"content": {"application/pdf": {}}}}
)
def pdf(key: int, version_id: int | None = None) -> Response:
    with database() as db:
        data = get_pdf(db, key, version_id)
        current = version_id or require(db, "papers", key)["version_id"]
        filename = version_info(db, key, current)["filename"]
    return Response(
        data,
        media_type="application/pdf",
        headers={"Content-Disposition": "inline; filename*=UTF-8''" + quote(filename, safe="")},
    )


@router.delete("/{key}", status_code=204)
def delete_paper(key: int, permanent: bool = False) -> Response:
    with database() as db:
        paper = require(db, "papers", key)
        if db.execute(
            "SELECT 1 FROM paper_merges WHERE keep_id=? OR source_id=?", (key, key)
        ).fetchone():
            raise HTTPException(409, "请先在回收站撤销合并，再删除文献")
        if permanent:
            if not paper["deleted_at"]:
                raise HTTPException(409, "文献需要先移入回收站")
            db.execute("DELETE FROM papers WHERE id=?", (key,))
        else:
            update(db, "papers", key, {"deleted_at": now()})
    return Response(status_code=204)


@router.post("/{key}/restore")
def restore_paper(key: int) -> dict:
    with database() as db:
        undo(db, key)
        update(db, "papers", key, {"deleted_at": None, "updated_at": now()})
        return get_paper(db, key)
