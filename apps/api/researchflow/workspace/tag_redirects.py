"""Flatten tag merges immediately, and keep retired identities distinct from future names."""

import sqlite3
from json import dumps


def retire(db: sqlite3.Connection, source: int, target: int | None = None) -> None:
    db.execute("UPDATE tag_redirects SET target_id=? WHERE target_id=?", (target, source))
    db.execute("INSERT INTO tag_redirects VALUES (?,?)", (source, target))
    db.execute("DELETE FROM tags WHERE id=?", (source,))


def resolve(db: sqlite3.Connection, tags: list[int]) -> list[int]:
    """Map references by ID only, retaining order and ignoring deleted targets."""
    if not tags:
        return []
    rows = db.execute(
        """SELECT t.id FROM json_each(?) old
           LEFT JOIN tag_redirects r ON r.source_id=old.value
           JOIN tags t ON t.id=CASE WHEN r.source_id IS NULL THEN old.value ELSE r.target_id END
           ORDER BY old.key""",
        (dumps(tags),),
    )
    return list(dict.fromkeys(row[0] for row in rows))


def check_sequence(db: sqlite3.Connection) -> None:
    """A rebuilt library must not hand a retired ID to a new tag."""
    collision = db.execute(
        "SELECT 1 FROM tag_redirects r JOIN tags t ON t.id=r.source_id LIMIT 1"
    ).fetchone()
    last = db.execute("SELECT max(source_id) FROM tag_redirects").fetchone()[0]
    sequence = db.execute("SELECT seq FROM sqlite_sequence WHERE name='tags'").fetchall()
    if collision or (
        last and (len(sequence) != 1 or type(sequence[0][0]) is not int or sequence[0][0] < last)
    ):
        raise ValueError("Invalid tag identity sequence")
