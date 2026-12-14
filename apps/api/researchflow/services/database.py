"""Additional data attached to the same SQLite workspace and its backups."""

import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from .. import store

TABLES = [
    """CREATE TABLE IF NOT EXISTS model_config(
     id INTEGER PRIMARY KEY CHECK(id=1),url TEXT NOT NULL,model TEXT NOT NULL,
     glossary TEXT NOT NULL,key_id TEXT NOT NULL DEFAULT '')""",
    """CREATE TABLE IF NOT EXISTS translations(
      sha TEXT NOT NULL, page INTEGER NOT NULL, fingerprint TEXT NOT NULL,
      language TEXT NOT NULL,original TEXT NOT NULL,translated TEXT NOT NULL,
      updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
      PRIMARY KEY(sha,page,fingerprint,language))""",
    """CREATE TABLE IF NOT EXISTS paper_text(
      sha TEXT NOT NULL,page INTEGER NOT NULL,body TEXT NOT NULL,ocr INTEGER DEFAULT 0,
      PRIMARY KEY(sha,page))""",
    """CREATE VIRTUAL TABLE IF NOT EXISTS research_index USING fts5(
     ref UNINDEXED,content,tokenize='unicode61')""",
    """CREATE TABLE IF NOT EXISTS documents(
      id INTEGER PRIMARY KEY AUTOINCREMENT,kind TEXT NOT NULL,title TEXT NOT NULL,
      body TEXT NOT NULL,project_id INTEGER,papers TEXT,runs TEXT,tags TEXT,evidence TEXT,
      updated_at TEXT DEFAULT CURRENT_TIMESTAMP)""",
    """CREATE TABLE IF NOT EXISTS analyses(
      id INTEGER PRIMARY KEY AUTOINCREMENT,question TEXT,answer TEXT,
      evidence TEXT,model TEXT,created_at TEXT DEFAULT CURRENT_TIMESTAMP)""",
]


@contextmanager
def workspace() -> Iterator[sqlite3.Connection]:
    with store.database() as db:
        for statement in TABLES:
            db.execute(statement)
        yield db
