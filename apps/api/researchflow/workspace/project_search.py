"""Search local metadata and document text. Return only labels and route identifiers."""

from sqlite3 import Connection
from typing import NamedTuple

from fastapi import APIRouter
from pydantic import BaseModel, Field

from ..library.keywords import folded, keyword_predicate
from ..library.listing import JOINS
from ..store import database

router = APIRouter()
LIMIT = 32


class Search(BaseModel):
    q: str = Field("", max_length=500)


class Collection(NamedTuple):
    kind: str
    label: str
    columns: str
    source: str
    match: str
    order: str = "updated_at DESC,id DESC"


def _sources(db: Connection, query: str) -> list[Collection]:
    return [
        Collection(
            "projects",
            "项目",
            "id,name",
            "FROM projects WHERE deleted_at IS NULL",
            """rf_match(name,description,(SELECT group_concat(t.name,' ') FROM project_tags l
               JOIN tags t ON l.tag_id=t.id WHERE l.project_id=projects.id))""",
        ),
        Collection(
            "papers",
            "文献",
            "p.id,p.title AS name,p.version_id",
            JOINS + "p.deleted_at IS NULL",
            keyword_predicate(db, query),
            "p.updated_at DESC,p.id DESC",
        ),
        Collection(
            "runs",
            "实验",
            "id,name",
            "FROM runs WHERE 1",
            "rf_match(name,filename,dataset,evaluation)",
            "id DESC",
        ),
        Collection(
            "notes",
            "笔记",
            "id,title AS name",
            "FROM documents WHERE kind='note'",
            "rf_match(title,body)",
        ),
        Collection(
            "reports",
            "报告",
            "id,title AS name",
            "FROM documents WHERE kind='report'",
            "rf_match(title,body)",
        ),
        Collection(
            "plots",
            "图表",
            "id,name,version",
            "FROM saved_plots WHERE 1",
            "rf_match(name,metric)",
            "id DESC",
        ),
        Collection(
            "jobs",
            "训练任务",
            "id,name,server_id",
            "FROM training_jobs WHERE server_id IS NOT NULL",
            "rf_match(name,id,(SELECT name FROM servers WHERE id=training_jobs.server_id))",
        ),
    ]


def _ranking(db: Connection, query: str) -> None:
    terms = tuple(dict.fromkeys(query.split()))

    def matches(*fields) -> bool:
        text = folded(" ".join(str(value) for value in fields if value is not None))
        return all(term in text for term in terms)

    db.create_function("rf_match", -1, matches, deterministic=True)
    db.create_function("rf_rank", 1, lambda name: _rank(name, query), deterministic=True)


def _rank(name: str, query: str) -> int:
    title = folded(name)
    if title == query:
        return 0
    if title.startswith(query):
        return 1
    return 2 if query in title else 3


def _select(db: Connection, table: Collection, query: str) -> list[dict]:
    # Only the fixed definitions above contribute SQL. Search terms live in bound functions.
    clause = f" AND {table.match}" if query not in table.label else ""
    sort = "rf_rank(name)," if query else ""
    sql = f"SELECT {table.columns} {table.source}{clause} ORDER BY {sort}{table.order} LIMIT ?"
    rows = db.execute(sql, (LIMIT if query else 2,))
    return [dict(row) | {"kind": table.kind} for row in rows]


@router.post("/search")
def find(body: Search) -> dict:
    query = folded(body.q.strip())
    with database() as db:
        _ranking(db, query)
        grouped = [_select(db, table, query) for table in _sources(db, query)]
        # Interleave categories at the same rank so a large library cannot hide a project.
        ranked = [(index, row) for rows in grouped for index, row in enumerate(rows)]
        ranked.sort(key=lambda pair: (_rank(pair[1]["name"], query), pair[0]))
        return {"items": [row for _, row in ranked[:LIMIT]]}
