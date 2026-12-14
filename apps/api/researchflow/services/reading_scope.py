"""Resolve reader-selected passages against their original PDF or current OCR text."""

from fastapi import HTTPException
from pydantic import BaseModel, ConfigDict, Field

from .database import workspace
from .paper_evidence import add_anchor, paragraph_digest
from .paragraphs import paragraphs
from .reading import document


class ParagraphRef(BaseModel):
    model_config = ConfigDict(extra="forbid")
    index: int = Field(gt=0)
    digest: str = Field(pattern="^[0-9a-f]{64}$")


class ReadingScope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    paper_id: int = Field(gt=0)
    version_id: int = Field(gt=0)
    page: int = Field(gt=0)
    paragraphs: list[ParagraphRef] = Field(min_length=1, max_length=8)


def resolve(scope: ReadingScope) -> list[dict]:
    if len({p.index for p in scope.paragraphs}) != len(scope.paragraphs):
        raise HTTPException(422, "同一段原文只需选一次。")
    with workspace() as db:
        doc = document(scope.paper_id, scope.version_id)
        active = db.execute(
            "SELECT 1 FROM papers WHERE id=? AND deleted_at IS NULL", (scope.paper_id,)
        ).fetchone()
        if not active:
            raise HTTPException(409, "文献已移入回收站，恢复后可继续阅读。")
    page = paragraphs(doc, scope.page)
    label = f"{doc['title']} · PDF #{doc['id']} 第 {scope.page} 页"
    items = []
    for ref in scope.paragraphs:
        parts = page["items"]
        text = parts[ref.index - 1]["original"] if ref.index <= len(parts) else ""
        if not text.strip() or paragraph_digest(text) != ref.digest:
            raise HTTPException(409, "原文已更新，请刷新段落并重新选择。")
        source = dict(kind="paper", id=scope.paper_id, label=label)
        add_anchor(source, (ref.index, text, "中文"), scope.page, doc)
        items.append(source)
    if sum(len(item["text"]) for item in items) > 16000:
        raise HTTPException(422, "原文超过 16000 字符，请分次选择。")
    return items
