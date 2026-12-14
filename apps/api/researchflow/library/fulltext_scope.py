"""The active PDF of each filtered, in-library reference, including borrowed merge versions."""

import json
from collections.abc import Iterator
from dataclasses import dataclass
from sqlite3 import Connection

from .filter_sql import _conditions, selection
from .organize import Filters


@dataclass(frozen=True)
class PDF:
    paper_id: int
    title: str
    version_id: int
    sha: str
    pages: int


def documents(db: Connection, filters: Filters, minimum_id: int | None = None) -> Iterator[PDF]:
    """Use the library sort for results and a stable numeric cursor for cache batches."""
    if minimum_id is None:
        sql, args = selection(db, filters)
    else:
        sql, args = _conditions(db, filters, False)
        sql += " AND p.version_id IS NOT NULL AND p.id>=? ORDER BY p.id"
        args.append(minimum_id)
    refs = db.execute("SELECT p.id,p.title,p.version_id,own.source_id " + sql, args)
    while batch := refs.fetchmany(128):
        ids = [row[2] for row in batch if row[2] is not None]
        if not ids:
            continue
        versions = db.execute(
            """SELECT id,paper_id,sha256,page_count FROM paper_versions
               WHERE id IN (SELECT value FROM json_each(?))""",
            (json.dumps(ids),),
        )
        by_id = {item[0]: item for item in versions}
        for paper, title, version, merged in batch:
            item = by_id.get(version)
            if item and item[1] in (paper, merged):
                yield PDF(paper, title, version, item[2], item[3])


def current(db: Connection, filters: Filters, doc: PDF) -> bool:
    """Check membership and immutable identity again after extraction outside the lock."""
    where, args = _conditions(db, filters, False)
    row = db.execute(
        "SELECT 1 "
        + where
        + """ AND p.id=? AND p.version_id=? AND EXISTS (
           SELECT 1 FROM paper_versions v WHERE v.id=p.version_id
           AND v.paper_id IN (p.id,own.source_id) AND v.sha256=? AND v.page_count=?
        )""",
        (*args, doc.paper_id, doc.version_id, doc.sha, doc.pages),
    ).fetchone()
    return row is not None
