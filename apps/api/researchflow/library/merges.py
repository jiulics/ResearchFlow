"""Undoable, one-to-one merges keep source metadata and immutable file ownership."""

import json
from sqlite3 import Connection

from fastapi import HTTPException

from ..workspace.links import associate, now, update
from .duplicates import similarity
from .listing import MEMBERSHIPS, get_paper


def active_id(db: Connection, key: int) -> int:
    row = db.execute("SELECT keep_id FROM paper_merges WHERE source_id=?", (key,)).fetchone()
    return row[0] if row else key


def _documents(db: Connection, source: int, keep: int) -> list[tuple[int, bool]]:
    changed = []
    for key, links in db.execute("SELECT id,papers FROM documents WHERE papers IS NOT NULL"):
        papers = json.loads(links)
        if source not in papers:
            continue
        changed.append((key, keep in papers))
        merged = list(dict.fromkeys(keep if p == source else p for p in papers))
        db.execute("UPDATE documents SET papers=? WHERE id=?", (json.dumps(merged), key))
    return changed


def _undo_documents(db: Connection, source: int, keep: int, links: list) -> None:
    for key, both in links:
        row = db.execute("SELECT papers FROM documents WHERE id=?", (key,)).fetchone()
        if not row:
            continue
        papers = json.loads(row[0])
        if keep in papers:
            if not both:
                papers.remove(keep)
            if source not in papers:
                papers.append(source)
            db.execute("UPDATE documents SET papers=? WHERE id=?", (json.dumps(papers), key))


def _links(db: Connection, main: dict, other: dict) -> dict:
    added = {}
    for target in MEMBERSHIPS:
        field = target + "_ids"
        added[target] = sorted(set(other[field]) - set(main[field]))
        associate(db, "paper", main["id"], target, added[target], merge=True)
    db.execute("DELETE FROM paper_projects WHERE paper_id=?", (other["id"],))
    return added


def _undo_links(db: Connection, source: int, keep: int, snapshot: dict) -> None:
    for target in MEMBERSHIPS:
        db.executemany(
            f"DELETE FROM paper_{target}s WHERE paper_id=? AND {target}_id=?",
            [(keep, key) for key in snapshot["added"][target]],
        )
    db.executemany(
        """INSERT OR IGNORE INTO paper_projects (paper_id,project_id)
        SELECT ?,id FROM projects WHERE id=?""",
        [(source, key) for key in snapshot["projects"]],
    )


def _complement(main: dict, other: dict) -> dict:
    fields = ("year", "authors", "doi", "arxiv_id", "abstract", "journal", "url", "favorite")
    values = {k: other[k] for k in fields if other[k] and not main[k]}
    if other["notes"] and main["notes"] != other["notes"]:
        values["notes"] = "\n\n".join(x for x in (main["notes"], other["notes"]) if x)
    if not main["version_id"] and other["version_id"]:
        values.update(version_id=other["version_id"], page=other["page"])
    return values


def merge(db: Connection, keep: int, source: int) -> dict:
    main, other = get_paper(db, keep), get_paper(db, source)
    if keep == source or any(p["deleted_at"] or p["merged_from"] for p in (main, other)):
        raise HTTPException(409, "请选择两条尚未合并的在库文献")
    if not similarity(main, other):
        raise HTTPException(409, "题名差异较大或编号冲突，请分别保留这两条记录")
    values = _complement(main, other)
    snapshot = {
        "before": {k: main[k] for k in values}
        | {"page": main["page"], "version_id": main["version_id"]},
        "after": values,
        "projects": other["project_ids"],
        "added": _links(db, main, other),
        "documents": _documents(db, source, keep),
    }
    stamp = now()
    db.execute(
        """INSERT INTO paper_merges (keep_id,source_id,snapshot,created_at)
                VALUES (?,?,?,?)""",
        (keep, source, json.dumps(snapshot), stamp),
    )
    if "authors" in values:
        values["authors"] = json.dumps(values["authors"], ensure_ascii=False)
    update(db, "papers", keep, values | {"updated_at": stamp})
    update(db, "papers", source, {"deleted_at": stamp, "updated_at": stamp})
    return get_paper(db, keep)


def undo(db: Connection, source: int) -> None:
    row = db.execute(
        "SELECT keep_id,snapshot FROM paper_merges WHERE source_id=?", (source,)
    ).fetchone()
    if not row:
        return
    keep, snapshot = row[0], json.loads(row[1])
    before, after = snapshot["before"], snapshot["after"]
    main = get_paper(db, keep)
    values = {
        key: before[key]
        for key in after
        if key not in ("page", "version_id") and main[key] == after[key]
    }
    if "authors" in values:
        values["authors"] = json.dumps(values["authors"], ensure_ascii=False)
    if db.execute(
        "SELECT 1 FROM paper_versions WHERE paper_id=? AND id=?", (source, main["version_id"])
    ).fetchone():
        values.update(version_id=before["version_id"], page=before["page"])
        update(db, "papers", source, {"page": main["page"], "version_id": main["version_id"]})
    _undo_links(db, source, keep, snapshot)
    _undo_documents(db, source, keep, snapshot["documents"])
    update(db, "papers", keep, values | {"updated_at": now()})
    db.execute("DELETE FROM paper_merges WHERE source_id=?", (source,))
