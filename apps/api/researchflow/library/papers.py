"""Reference metadata, memberships and identifier-based matching."""

import json
from sqlite3 import Connection

from fastapi import HTTPException

from ..workspace.links import associate, ids, now, require, update
from .files import linked_files, version_info
from .models import PaperData, PaperEdit

MEMBERSHIPS = ("project", "folder", "tag", "run")


def get_paper(db: Connection, paper_id: int) -> dict:
    paper = require(db, "papers", paper_id)
    paper["authors"] = json.loads(paper["authors"])
    paper["versions"] = linked_files(db, paper_id, "paper_versions", "page_count")
    paper["attachments"] = linked_files(db, paper_id, "attachments", "content_type")
    version = next((f for f in paper["versions"] if f["id"] == paper["version_id"]), {})
    paper.update(
        filename=version.get("filename", ""),
        sha256=version.get("sha256", ""),
        page_count=version.get("page_count", 0),
    )
    for target in MEMBERSHIPS:
        paper[f"{target}_ids"] = ids(db, "paper", paper_id, target)
    return paper


def find_duplicate(
    db: Connection, doi: str, arxiv_id: str, exclude: int | None = None
) -> int | None:
    candidates = db.execute(
        """SELECT id, doi, arxiv_id FROM papers
        WHERE (id IS NOT ?) AND ((doi=? AND doi!='') OR (arxiv_id=? AND arxiv_id!=''))""",
        (exclude, doi, arxiv_id),
    )
    for key, known_doi, known_arxiv in candidates:
        if arxiv_id and known_arxiv and arxiv_id != known_arxiv:
            continue
        if doi and known_doi and doi != known_doi:
            continue
        return key
    return None


def memberships(db: Connection, paper_id: int, values: dict, merge=False) -> None:
    for target in MEMBERSHIPS:
        if f"{target}_ids" in values:
            associate(db, "paper", paper_id, target, values.pop(f"{target}_ids"), merge=merge)


def create_paper(db: Connection, data: PaperData) -> dict:
    values = data.model_dump()
    key = find_duplicate(db, data.doi, data.arxiv_id)
    duplicate = key is not None
    if not duplicate:
        values["authors"] = json.dumps(data.authors, ensure_ascii=False)
        values["created_at"] = now()
        key = db.execute(
            """INSERT INTO papers
        (title,authors,year,doi,arxiv_id,abstract,journal,url,notes,status,page,created_at,updated_at)
        VALUES(:title,:authors,:year,:doi,:arxiv_id,:abstract,:journal,:url,:notes,:status,:page,
        :created_at,:created_at)""",
            values,
        ).lastrowid
    memberships(db, key, values, merge=True)
    return {**get_paper(db, key), "duplicate": duplicate}


def edit_paper(db: Connection, paper_id: int, body: PaperEdit) -> dict:
    old = require(db, "papers", paper_id)
    values = body.model_dump(exclude_unset=True)
    if values.get("title", True) is None:
        raise HTTPException(422, "请填写文献标题")
    if "authors" in values:
        values["authors"] = json.dumps(body.authors, ensure_ascii=False)
    doi = values.get("doi", old["doi"])
    arxiv = values.get("arxiv_id", old["arxiv_id"])
    if find_duplicate(db, doi, arxiv, paper_id):
        raise HTTPException(409, "该 DOI 或 arXiv 编号已被使用")
    if "version_id" in values:
        if body.version_id is None:
            raise HTTPException(422, "请选择有效文档版本")
        values.setdefault("page", 1)
    current = values.get("version_id", old["version_id"])
    if current and values.get("page", 1) > version_info(db, paper_id, current)["page_count"]:
        raise HTTPException(422, "阅读页超出文档页数")
    memberships(db, paper_id, values)
    update(db, "papers", paper_id, {**values, "updated_at": now()})
    return get_paper(db, paper_id)


def list_papers(db: Connection, filters: dict, query: str, trash: bool) -> list[dict]:
    sql = "SELECT id FROM papers WHERE (deleted_at IS NOT NULL)=?"
    values = [trash]
    for key, related in filters.items():
        if related is not None:
            sql += f" AND id IN (SELECT paper_id FROM paper_{key}s WHERE {key}_id=?)"
            values.append(related)
    items = []
    for row in db.execute(sql + " ORDER BY updated_at DESC,id DESC", values):
        paper = get_paper(db, row[0])
        haystack = " ".join(
            str(paper[f])
            for f in (
                "title",
                "authors",
                "year",
                "doi",
                "arxiv_id",
                "journal",
                "abstract",
                "filename",
                "notes",
            )
        )
        if query.strip().casefold() in haystack.casefold():
            items.append(paper)
    return items
