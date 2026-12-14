"""Build the same SQL predicates for previews, paging, bulk selection and exports."""

import json
from sqlite3 import Connection

from .keywords import author_predicate, folded, keyword_predicate
from .listing import JOINS
from .organize import Filters

DESCENDANTS = """p.id IN (
    WITH RECURSIVE subtree(id) AS (
        SELECT ? UNION SELECT f.id FROM folders f JOIN subtree s ON f.parent_id=s.id
    )
    SELECT paper_id FROM paper_folders WHERE folder_id IN (SELECT id FROM subtree)
)"""
ALL_TAGS = """p.id IN (
    SELECT paper_id FROM paper_tags WHERE tag_id IN (SELECT value FROM json_each(?))
    GROUP BY paper_id HAVING count(*)=?
)"""
INBOX = "NOT EXISTS (SELECT 1 FROM paper_folders pf WHERE pf.paper_id=p.id)"


def _memberships(f: Filters, criteria: list[str], params: list) -> None:
    if f.project:
        criteria.append("p.id IN (SELECT paper_id FROM paper_projects WHERE project_id=?)")
        params.append(f.project)
    if f.folder:
        criteria.append(DESCENDANTS)
        params.append(f.folder)
    tags = set(f.tags or [])
    if f.tag:
        tags.add(f.tag)
    if tags:
        criteria.append(ALL_TAGS)
        params.extend((json.dumps(sorted(tags)), len(tags)))


def _conditions(db: Connection, f: Filters, trash: bool) -> tuple[str, list]:
    criteria = ["p.deleted_at IS NOT NULL" if trash else "p.deleted_at IS NULL"]
    params = []
    status = f.status or (f.view if f.view in {"unread", "reading", "read"} else None)
    if f.view == "favorite":
        criteria.append("p.favorite=1")
    elif f.view == "inbox":
        criteria.append(INBOX)
    for predicate, value in (
        ("p.status=?", status),
        ("p.year>=?", f.year_from),
        ("p.year<=?", f.year_to),
    ):
        if value is not None:
            criteria.append(predicate)
            params.append(value)
    _memberships(f, criteria, params)
    if f.author and f.author.strip():
        criteria.append(author_predicate(db, f.author))
    if f.search.strip():
        criteria.append(keyword_predicate(db, f.search))
    return JOINS + " AND ".join(criteria), params


def count_matches(db: Connection, filters: Filters, trash: bool) -> int:
    where, params = _conditions(db, filters, trash)
    return db.execute("SELECT count(*) " + where, params).fetchone()[0]


def selection(db: Connection, filters: Filters, trash: bool = False) -> tuple[str, list]:
    where, params = _conditions(db, filters, trash)
    order = "p.updated_at DESC,p.id DESC"
    if filters.order == "year":
        order = "p.year DESC," + order
    elif filters.order == "title":
        db.create_function("rf_title", 1, folded, deterministic=True)
        order = "rf_title(p.title)," + order
    return where + " ORDER BY " + order, params


def matching_ids(db: Connection, filters: Filters, limit: int = -1) -> list[int]:
    sql, params = selection(db, filters)
    rows = db.execute("SELECT p.id " + sql + " LIMIT ?", [*params, limit])
    return [row[0] for row in rows]
