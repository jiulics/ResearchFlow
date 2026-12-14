"""Non-primary files are returned only as downloads, never served as active content."""

from hashlib import sha256
from urllib.parse import quote

from fastapi import APIRouter, Response, UploadFile

from ..store import NotFound, database
from ..workspace.links import now, require
from .files import linked_files, read_upload

router = APIRouter(prefix="/api", tags=["Attachments"])


@router.get("/papers/{paper_id}/attachments")
def attachments(paper_id: int) -> list[dict]:
    with database() as db:
        require(db, "papers", paper_id)
        return linked_files(db, paper_id, "attachments", "content_type")


@router.post("/papers/{paper_id}/attachments", status_code=201)
def add_attachment(paper_id: int, file: UploadFile) -> dict:
    filename, data = read_upload(file)
    digest = sha256(data).hexdigest()
    with database() as db:
        require(db, "papers", paper_id)
        db.execute(
            """INSERT OR IGNORE INTO attachments
            (paper_id,filename,sha256,content,content_type,created_at) VALUES (?,?,?,?,?,?)""",
            (
                paper_id,
                filename,
                digest,
                data,
                file.content_type or "application/octet-stream",
                now(),
            ),
        )
        files = linked_files(db, paper_id, "attachments", "content_type")
        return next(entry for entry in files if entry["sha256"] == digest)


@router.get("/attachments/{key}")
def download_attachment(key: int) -> Response:
    with database() as db:
        item = require(db, "attachments", key)
        return Response(
            item["content"],
            media_type="application/octet-stream",
            headers={
                "Content-Disposition": "attachment; filename*=UTF-8''"
                + quote(item["filename"], safe="")
            },
        )


@router.delete("/attachments/{key}", status_code=204)
def delete_attachment(key: int) -> Response:
    with database() as db:
        if db.execute("DELETE FROM attachments WHERE id=?", (key,)).rowcount == 0:
            raise NotFound("附件不存在")
    return Response(status_code=204)
