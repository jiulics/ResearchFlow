"""Editable notes and report drafts share links to the underlying research records."""

import json
from io import BytesIO
from typing import Literal

from fastapi import APIRouter, HTTPException, Response
from pydantic import BaseModel, Field

from ..store import NotFound
from . import figures
from .database import workspace
from .output import attachment, typeset

router = APIRouter(prefix="/api/documents")
Kind = Literal["note", "report"]
LINKS = ("papers", "runs", "tags", "evidence")


class Draft(BaseModel):
    kind: Kind
    title: str = Field(min_length=1, max_length=500)
    body: str = Field(default="", max_length=2000000)
    project_id: int | None = None
    papers: list[int] = []
    runs: list[int] = []
    tags: list[int] = []
    evidence: list[dict] = []


def decode(row):
    if row is None:
        raise NotFound("未找到该文档")
    return dict(row) | {k: json.loads(row[k]) for k in LINKS}


@router.get("")
def documents(kind: Kind | None = None, project_id: int | None = None):
    with workspace() as db:
        rows = db.execute(
            """SELECT * FROM documents WHERE (? IS NULL OR kind=?)
            AND (? IS NULL OR project_id=?) ORDER BY updated_at DESC,id DESC""",
            (kind, kind, project_id, project_id),
        )
        return [decode(row) for row in rows]


@router.get("/{key}")
def get(key: int):
    with workspace() as db:
        return decode(db.execute("SELECT * FROM documents WHERE id=?", (key,)).fetchone())


def save(body: Draft, key: int | None = None):
    data = body.model_dump()
    if not data["title"].strip():
        raise HTTPException(422, "请输入标题")
    for link in LINKS:
        data[link] = json.dumps(data[link], ensure_ascii=False)
    with workspace() as db:
        if key is None:
            key = db.execute(
                """INSERT INTO documents(kind,title,body,project_id,papers,runs,tags,evidence)
                VALUES(:kind,:title,:body,:project_id,:papers,:runs,:tags,:evidence)""",
                data,
            ).lastrowid
        else:
            db.execute(
                """UPDATE documents SET kind=:kind,title=:title,body=:body,
                project_id=:project_id,papers=:papers,runs=:runs,tags=:tags,evidence=:evidence,
                updated_at=CURRENT_TIMESTAMP WHERE id=:id""",
                data | {"id": key},
            )
        return decode(db.execute("SELECT * FROM documents WHERE id=?", (key,)).fetchone())


@router.post("", status_code=201)
def create(body: Draft):
    return save(body)


@router.put("/{key}")
def edit(key: int, body: Draft):
    return save(body, key)


@router.delete("/{key}")
def remove(key: int):
    with workspace() as db:
        if not db.execute("DELETE FROM documents WHERE id=?", (key,)).rowcount:
            raise NotFound("未找到该文档")
    return Response(status_code=204)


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
def export(key: int, format: Literal["pdf", "md", "docx"]):
    doc = get(key)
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
