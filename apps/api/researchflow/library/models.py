"""Validation of user-entered references and PDF annotations."""

from typing import Literal
from urllib.parse import urlsplit

from pydantic import BaseModel, ConfigDict, Field, field_validator

from ..workspace.projects import Key, Name


class PaperData(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: Name
    authors: list[str] = Field(default_factory=list)
    year: int | None = Field(None, ge=1, le=9999)
    doi: str = ""
    arxiv_id: str = ""
    abstract: str = ""
    journal: str = ""
    url: str = ""
    notes: str = ""
    status: Literal["unread", "reading", "read"] = "unread"
    page: Key = 1
    favorite: bool = False
    project_ids: list[Key] = Field(default_factory=list)
    folder_ids: list[Key] = Field(default_factory=list)
    tag_ids: list[Key] = Field(default_factory=list)
    run_ids: list[Key] = Field(default_factory=list)

    @field_validator("url")
    @classmethod
    def valid_url(cls, value: str) -> str:
        if value:
            parsed = urlsplit(value)
            if parsed.scheme not in ("http", "https") or not parsed.hostname:
                raise ValueError("文献链接需为 http 或 https 地址")
        return value

    @field_validator("doi")
    @classmethod
    def canonical_doi(cls, value: str) -> str:
        value = value.strip().lower()
        for prefix in (
            "doi:",
            "https://doi.org/",
            "http://doi.org/",
            "https://dx.doi.org/",
            "http://dx.doi.org/",
        ):
            value = value.removeprefix(prefix)
        return value.strip()

    @field_validator("arxiv_id")
    @classmethod
    def canonical_arxiv(cls, value: str) -> str:
        return value.strip().removeprefix("arXiv:").removeprefix("https://arxiv.org/abs/").strip()


class PaperEdit(PaperData):
    title: Name | None = None
    version_id: Key | None = None


class AnnotationData(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)
    page: Key = 1
    kind: Literal["highlight", "note", "underline"] = "highlight"
    text: str = ""
    quote: str = ""
    color: str = "#ffe58f"
    rects: list[list[float]] = Field(default_factory=list)
    version_id: Key | None = None

    @field_validator("rects")
    @classmethod
    def rectangles(cls, rects: list[list[float]]) -> list[list[float]]:
        if any(len(rect) != 4 for rect in rects):
            raise ValueError("标注区域须提供四个坐标")
        return rects
