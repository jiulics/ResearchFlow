"""Fetch related metadata in batches. Original PDF and attachment bytes stay on disk."""

import json
from sqlite3 import Connection

from ..store import NotFound
from .keywords import keyword_predicate
from .pdf_links import attach_pdf_links

MEMBERSHIPS = ("project", "folder", "tag", "run")
JOINS = """FROM papers p LEFT JOIN paper_merges own ON own.keep_id=p.id
    LEFT JOIN paper_merges archived ON archived.source_id=p.id WHERE """
SELECT = "SELECT p.*, own.source_id AS merged_from, archived.keep_id AS merged_into " + JOINS


def _hydrate(db: Connection, records: list[dict]) -> list[dict]:
    if not records:
        return []
    by_id = {p["id"]: p for p in records}
    for paper in records:
        paper.update(
            authors=json.loads(paper["authors"]),
            favorite=bool(paper["favorite"]),
            versions=[],
            attachments=[],
            filename="",
            sha256="",
            page_count=0,
        )
        for target in MEMBERSHIPS:
            paper[f"{target}_ids"] = []
    keys = json.dumps(list(by_id))
    for target in MEMBERSHIPS:
        for owner, key in db.execute(
            f"""SELECT paper_id,{target}_id FROM paper_{target}s
                WHERE paper_id IN (SELECT value FROM json_each(?)) ORDER BY paper_id,{target}_id""",
            (keys,),
        ):
            by_id[owner][f"{target}_ids"].append(key)

    # A merged reference shares access to the originals, retaining their old URLs and IDs.
    owners = by_id | {p["merged_from"]: p for p in records if p["merged_from"]}
    for table, name, field in (
        ("paper_versions", "versions", "page_count"),
        ("attachments", "attachments", "content_type"),
    ):
        rows = db.execute(
            f"""SELECT paper_id,id,filename,sha256,length(content) AS size,created_at,{field}
                FROM {table} WHERE paper_id IN (SELECT value FROM json_each(?)) ORDER BY id DESC""",
            (json.dumps(list(owners)),),
        )
        for row in rows:
            item = dict(row)
            paper = owners[item.pop("paper_id")]
            paper[name].append(item)
            if name == "versions" and item["id"] == paper["version_id"]:
                paper.update({key: item[key] for key in ("page_count", "filename", "sha256")})
    return attach_pdf_links(db, records)


def get_paper(db: Connection, paper_id: int) -> dict:
    row = db.execute(SELECT + "p.id=?", (paper_id,)).fetchone()
    if not row:
        raise NotFound("未找到这篇文献")
    return _hydrate(db, [dict(row)])[0]


def list_papers(db: Connection, filters: dict, query: str, trash: bool) -> list[dict]:
    sql = SELECT + "(p.deleted_at IS NOT NULL)=?"
    values = [trash]
    for key, related in filters.items():
        if related is not None and key in MEMBERSHIPS:
            sql += f" AND p.id IN (SELECT paper_id FROM paper_{key}s WHERE {key}_id=?)"
            values.append(related)
    if query.strip():
        sql += " AND " + keyword_predicate(db, query)
    rows = db.execute(sql + " ORDER BY p.updated_at DESC,p.id DESC", values)
    return _hydrate(db, [dict(row) for row in rows])


def get_papers(db: Connection, ids: list[int]) -> list[dict]:
    """Fetch each record once, preserving the caller's order and duplicate references."""
    rows = db.execute(SELECT + "p.id IN (SELECT value FROM json_each(?))", (json.dumps(ids),))
    papers = _hydrate(db, [dict(row) for row in rows])
    by_id = {paper["id"]: paper for paper in papers}
    return [by_id[key] for key in ids]
