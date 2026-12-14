"""Persistent smart collections and reversible reference merges."""

SCHEMA = (
    """CREATE TABLE IF NOT EXISTS smart_collections (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL COLLATE NOCASE UNIQUE, filters TEXT NOT NULL,
        created_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS paper_merges (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        keep_id INTEGER NOT NULL UNIQUE REFERENCES papers(id),
        source_id INTEGER NOT NULL UNIQUE REFERENCES papers(id),
        snapshot TEXT NOT NULL, created_at TEXT NOT NULL)""",
)
