"""Retired tag identities are never resolved by a label's potentially reused name."""

import sqlite3


def upgrade(db: sqlite3.Connection) -> None:
    db.execute("""CREATE TABLE IF NOT EXISTS tag_redirects(
        source_id INTEGER PRIMARY KEY CHECK(source_id > 0),
        target_id INTEGER REFERENCES tags(id) ON DELETE SET NULL,
        CHECK(source_id != target_id)
    ) WITHOUT ROWID""")
    db.execute("CREATE INDEX IF NOT EXISTS ix_tag_redirects_target ON tag_redirects(target_id)")
