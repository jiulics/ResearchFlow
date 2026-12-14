"""Editable notes and report drafts share links to the underlying research records."""

from io import BytesIO
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from ..store import NotFound
from . import document_history as history
from . import figures
from .database import workspace
from .output import attachment, typeset

router = APIRouter(prefix="/api/documents")
Kind = Literal["note", "report"]
Format = Literal["pdf", "md", "docx"]


class Draft(BaseModel):
    kind: Kind
    version: int | None = Field(None, ge=1)
    title: str = Field(min_length=1, max_length=500)
    body: str = Field(default="", max_length=2000000)
    project_id: int | None = None
    papers: list[int] = []
    runs: list[int] = []
    tags: list[int] = []
    evidence: list[dict] = []


class Restore(BaseModel):
    expected_version: int = Field(ge=1)


@router.get("")
def documents(kind: Kind | None = None, project_id: int | None = None):
    with workspace() as db:
        rows = db.execute(
            history.QUERY
            + """ WHERE (? IS NULL OR kind=?)
            AND (? IS NULL OR project_id=?) ORDER BY updated_at DESC,id DESC""",
            (kind, kind, project_id, project_id),
        )
        return [history.decode(row) for row in rows]


@router.get("/{key}")
def get(key: int):
    with workspace() as db:
        return history.sync(db, key)


def save(body: Draft, key: int | None = None):
    if not body.title.strip():
        raise HTTPException(422, "请输入标题")
    data = body.model_dump(exclude={"version"})
    with workspace() as db:
        if key is not None:
            latest = history.expect_version(db, key, body.version)
            if all(latest[k] == value for k, value in data.items()):
                return latest
        key = history.write(db, key, data)
        return history.sync(db, key)


@router.post("", status_code=201)
def create(body: Draft):
    return save(body)


@router.put("/{key}")
def edit(key: int, body: Draft):
    return save(body, key)


@router.delete("/{key}")
def remove(key: int, expected_version: int | None = None):
    with workspace() as db:
        if expected_version is not None:
            history.expect_version(db, key, expected_version)
        if not db.execute("DELETE FROM documents WHERE id=?", (key,)).rowcount:
            raise NotFound("未找到该文档")
    return Response(status_code=204)


@router.get("/{key}/versions")
def versions(key: int):
    with workspace() as db:
        return history.versions(db, key)


@router.get("/{key}/versions/{version}")
def snapshot(key: int, version: int):
    with workspace() as db:
        return history.version(db, key, version)


@router.post("/{key}/versions/{version}/restore")
def restore(key: int, version: int, body: Restore):
    with workspace() as db:
        return history.restore(db, key, version, body.expected_version)


def word_document(title, body):
    from docx import Document
    from docx.oxml.ns import qn
    from docx.shared import Inches

    doc = Document()
    doc.styles["Normal"].font.name = "Calibri"
    doc.styles["Normal"].element.rPr.rFonts.set(qn("w:eastAsia"), "Microsoft YaHei")
    doc.add_heading(title, 0)
    for line in body.splitlines():
        if item := figures.picture(line):
            doc.add_picture(item[0], width=Inches(5.9))
            doc.add_paragraph(item[1], style="Caption")
        elif line.startswith("#"):
            doc.add_heading(line.lstrip("# "), min(6, len(line) - len(line.lstrip("#"))))
        elif line.startswith("- "):
            doc.add_paragraph(line[2:], style="List Bullet")
        else:
            doc.add_paragraph(line)
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()


@router.get("/{key}/export")
def export(key: int, format: Format):
    return render(get(key), format)


@router.get("/{key}/versions/{version}/export")
def export_version(key: int, version: int, format: Format | Literal["json"]):
    item = snapshot(key, version)
    if format == "json":
        data = history.serialize({"document": item["document"], "sources": item["sources"]})
        return attachment(data, format, "application/json")
    return render(item["document"], format)


def render(doc: dict, format: Format):
    body = doc["body"]
    refs = [
        f"[{i}] {item.get('label', '')}  {item.get('text', '')}"
        for i, item in enumerate(doc["evidence"], 1)
    ]
    if refs:
        body += "\n\n## 引用来源\n\n" + "\n\n".join(refs)
    if format == "md":
        return attachment(
            "# " + doc["title"] + "\n\n" + figures.embed(body), format, "text/markdown"
        )
    if format == "pdf":
        return attachment(typeset(doc["title"], body, images=True), format, "application/pdf")
    mime = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    return attachment(word_document(doc["title"], body), format, mime)
