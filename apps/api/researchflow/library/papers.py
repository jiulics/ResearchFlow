"""Reference metadata, memberships and identifier-based matching."""

import json
from sqlite3 import Connection
from typing import NamedTuple

from fastapi import HTTPException

from ..workspace.links import associate, now, require, update
from .files import version_info
from .listing import MEMBERSHIPS
from .listing import get_paper as get_paper
from .listing import list_papers as list_papers
from .merges import active_id
from .models import PaperData, PaperEdit


def find_duplicate(
    db: Connection, doi: str, arxiv_id: str, exclude: int | None = None
) -> int | None:
    if not doi and not arxiv_id:
        return None
    candidates = db.execute(
        """SELECT coalesce(m.keep_id,p.id), doi, arxiv_id FROM papers p
        LEFT JOIN paper_merges m ON m.source_id=p.id
        WHERE (coalesce(m.keep_id,p.id) IS NOT ?) AND ((doi=? AND doi!='') OR (arxiv_id=? AND arxiv_id!=''))""",
        (exclude, doi, arxiv_id),
    )
    for key, known_doi, known_arxiv in candidates:
        if arxiv_id and known_arxiv and arxiv_id.casefold() != known_arxiv.casefold():
            continue
        if doi and known_doi and doi.casefold() != known_doi.casefold():
            continue
        return key
    return None


def memberships(db: Connection, paper_id: int, values: dict, merge=False) -> None:
    for target in MEMBERSHIPS:
        if f"{target}_ids" in values:
            associate(db, "paper", paper_id, target, values.pop(f"{target}_ids"), merge=merge)


class PaperMatch(NamedTuple):
    key: int
    duplicate: bool
    trashed: bool = False


def is_trashed(db: Connection, key: int) -> bool:
    return (
        db.execute("SELECT deleted_at IS NOT NULL FROM papers WHERE id=?", (key,)).fetchone()[0]
        == 1
    )


def upsert_paper(db: Connection, data: PaperData) -> PaperMatch:
    values = data.model_dump()
    key = find_duplicate(db, data.doi, data.arxiv_id)
    duplicate = key is not None
    if key is not None and is_trashed(db, key):
        return PaperMatch(key, True, True)
    if not duplicate:
        values["authors"] = json.dumps(data.authors, ensure_ascii=False)
        values["created_at"] = now()
        key = db.execute(
            """INSERT INTO papers
        (title,authors,year,doi,arxiv_id,abstract,journal,url,notes,status,page,favorite,created_at,updated_at)
        VALUES(:title,:authors,:year,:doi,:arxiv_id,:abstract,:journal,:url,:notes,:status,:page,:favorite,
        :created_at,:created_at)""",
            values,
        ).lastrowid
    memberships(db, key, values, merge=True)
    return PaperMatch(key, duplicate)


def create_paper(db: Connection, data: PaperData) -> dict:
    match = upsert_paper(db, data)
    return {**get_paper(db, match.key), "duplicate": match.duplicate}


def edit_paper(db: Connection, paper_id: int, body: PaperEdit) -> dict:
    old = require(db, "papers", paper_id)
    if active_id(db, paper_id) != paper_id:
        raise HTTPException(409, "已合并的记录可从回收站恢复后编辑")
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
