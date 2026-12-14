"""Build a stable preview of tag references without reading document or PDF bodies."""

import json
from dataclasses import dataclass, field
from hashlib import sha256
from sqlite3 import Connection

from fastapi import HTTPException

from ..services.document_history import serialize

# An annotation on a merged paper is still visible through the retained paper.
OWNERS = {
    "paper": ("papers p", "p"),
    "project": ("projects p", "p"),
    "annotation": (
        """annotations a LEFT JOIN paper_merges m ON m.source_id=a.paper_id
           JOIN papers p ON p.id=coalesce(m.keep_id,a.paper_id)""",
        "a",
    ),
}
KINDS = ("papers", "projects", "annotations", "notes", "reports", "collections")
DOCUMENTS = """SELECT d.id,d.kind,d.tags,d.updated_at,
    (SELECT max(version) FROM document_versions WHERE document_id=d.id)
    FROM documents d WHERE EXISTS (
        SELECT 1 FROM json_each(d.tags) WHERE value IN (?,?)
    ) ORDER BY d.id"""


def empty_counts() -> dict:
    return {
        kind: dict.fromkeys(("source", "target", "overlap", "merged", "trashed"), 0)
        for kind in KINDS
    }


@dataclass
class TagPlan:
    source: dict
    target: dict
    counts: dict = field(default_factory=empty_counts)
    documents: list[tuple[str, int]] = field(default_factory=list)
    collections: list[tuple[str, int]] = field(default_factory=list)

    def __post_init__(self) -> None:
        self._digest = sha256(serialize([self.source, self.target]).encode())

    def bind(self, kind: str, row) -> None:
        # Equal totals do not imply equal resources or historical redirects.
        self._digest.update(serialize([kind, *row]).encode())

    def record(self, kind: str, row, source: bool, target: bool, trash: bool = False) -> None:
        self.bind(kind, row)
        counts = self.counts[kind]
        counts["source"] += source
        counts["target"] += target
        counts["overlap"] += source and target
        counts["merged"] += 1
        counts["trashed"] += source and trash

    def summary(self) -> dict:
        return {
            "source": self.source,
            "target": self.target,
            "counts": self.counts,
            "fingerprint": self._digest.hexdigest(),
        }


def remap(tags: list[int], source: int, target: int) -> list[int]:
    return list(dict.fromkeys(target if tag == source else tag for tag in tags))


def collect_json(db: Connection, plan: TagPlan, source: int, target: int) -> None:
    for row in db.execute(DOCUMENTS, (source, target)):
        tags = json.loads(row["tags"])
        plan.record(row["kind"] + "s", row, source in tags, target in tags)
        if source in tags:
            plan.documents.append((serialize(remap(tags, source, target)), row["id"]))

    for row in db.execute("SELECT id,name,filters FROM smart_collections ORDER BY id"):
        filters = json.loads(row["filters"])
        tags = filters.get("tags") or []
        selected = [filters.get("tag"), *tags]
        if source not in selected and target not in selected:
            continue
        plan.record("collections", row, source in selected, target in selected)
        if source not in selected:
            continue
        if filters.get("tag") == source:
            filters["tag"] = target
        if tags:
            merged = remap(tags, source, target)
            filters["tags"] = [tag for tag in merged if tag != filters.get("tag")]
        plan.collections.append((serialize(filters), row["id"]))


def preview(db: Connection, source: int, target: int, *, applying: bool = False) -> TagPlan:
    if source == target:
        raise HTTPException(422, "请选择两个不同的标签")
    rows = db.execute("SELECT * FROM tags WHERE id IN (?,?)", (source, target))
    tags = {row["id"]: dict(row) for row in rows}
    if len(tags) != 2:
        raise HTTPException(409 if applying else 404, "标签已移除，请重新选择")
    plan = TagPlan(tags[source], tags[target])
    for row in db.execute(
        "SELECT source_id,target_id FROM tag_redirects WHERE target_id IN (?,?) ORDER BY source_id",
        (source, target),
    ):
        plan.bind("redirect", row)
    for owner, (table, alias) in OWNERS.items():
        query = f"""SELECT {alias}.id, max(t.tag_id=?), max(t.tag_id=?),
                   p.deleted_at, {alias}.updated_at
            FROM {table} JOIN {owner}_tags t ON t.{owner}_id={alias}.id
            WHERE t.tag_id IN (?,?) GROUP BY {alias}.id ORDER BY {alias}.id"""
        for row in db.execute(query, (source, target, source, target)):
            plan.record(owner + "s", row, bool(row[1]), bool(row[2]), row[3] is not None)
    collect_json(db, plan, source, target)
    return plan
