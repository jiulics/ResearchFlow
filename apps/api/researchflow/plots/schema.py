"""Saved figures remain accessible independently of the current experiment library."""

import sqlite3

STYLE_SCHEMA = """
CREATE TABLE IF NOT EXISTS plot_styles (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL UNIQUE,
    appearance TEXT NOT NULL,
    updated_at TEXT NOT NULL
)
"""

SCHEMA = """
CREATE TABLE IF NOT EXISTS saved_plots (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    version INTEGER NOT NULL,
    created_at TEXT NOT NULL,
    metric TEXT NOT NULL,
    config TEXT NOT NULL,
    sources TEXT NOT NULL,
    image BLOB NOT NULL,
    UNIQUE (name, version)
)
"""


def ensure(db: sqlite3.Connection) -> None:
    db.execute(SCHEMA)


def ensure_styles(db: sqlite3.Connection) -> None:
    db.execute(STYLE_SCHEMA)
