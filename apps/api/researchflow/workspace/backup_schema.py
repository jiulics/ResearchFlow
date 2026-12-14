"""Compare imported SQLite objects to schema definitions created by this build."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from time import monotonic

from ..middleware import MAX_FILE_BYTES
from ..migrations import CURRENT, library

EXPERIMENTS = {"runs", "observations", "sqlite_sequence"}
LIBRARY = EXPERIMENTS | set(library.TABLES) | {f"{a}_{b}s" for a, b in library.LINKS}
V8_TABLES = {"tag_redirects"}
V7_TABLES = {"paper_pdf_links"}
V6_TABLES = {
    "external_watches",
    "external_samples",
    "reading_positions",
    "project_jobs",
    "project_plots",
    "annotation_tags",
    "annotation_origins",
}
V5_TABLES = {
    "analysis_details",
    "plot_styles",
    "document_versions",
    "training_context",
    "remote_results",
}
Object = tuple[str, str, str, str]


@contextmanager
def read_only(path: Path) -> Iterator[sqlite3.Connection]:
    uri = path.as_uri() + "?mode=ro&immutable=1"
    with closing(sqlite3.connect(uri, uri=True)) as db:
        db.setconfig(sqlite3.SQLITE_DBCONFIG_DEFENSIVE, True)
        db.setconfig(sqlite3.SQLITE_DBCONFIG_TRUSTED_SCHEMA, False)
        db.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_TRIGGER, False)
        db.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_VIEW, False)
        if hasattr(sqlite3, "SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION"):
            db.setconfig(sqlite3.SQLITE_DBCONFIG_ENABLE_LOAD_EXTENSION, False)
        db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
        db.setlimit(sqlite3.SQLITE_LIMIT_SQL_LENGTH, 100_000)
        db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, MAX_FILE_BYTES + 1024**2)
        db.setlimit(sqlite3.SQLITE_LIMIT_COLUMN, 128)
        db.setlimit(sqlite3.SQLITE_LIMIT_EXPR_DEPTH, 50)
        db.execute("PRAGMA query_only=ON")
        deadline = monotonic() + 45 + path.stat().st_size / (16 * 1024**2)
        db.set_progress_handler(lambda: int(monotonic() > deadline), 10_000)
        yield db


def catalog(db: sqlite3.Connection) -> set[Object]:
    rows = db.execute("SELECT type,name,tbl_name,sql FROM sqlite_schema LIMIT 129").fetchall()
    if len(rows) > 128 or any(kind not in {"table", "index"} for kind, *_ in rows):
        raise ValueError("Unexpected schema objects")
    return {(kind, name, owner, "".join((sql or "").split())) for kind, name, owner, sql in rows}


def discard_old_index(objects: set[Object]) -> set[Object]:
    """Only the application's old, transient FTS5 index may be omitted during migration."""
    with closing(sqlite3.connect(":memory:")) as scratch:
        scratch.execute("CREATE VIRTUAL TABLE research_index USING fts5(ref UNINDEXED,content)")
        base = catalog(scratch)
        if base <= objects:
            return objects - base
        scratch.execute("DROP TABLE research_index")
        scratch.execute(
            "CREATE VIRTUAL TABLE research_index USING fts5(ref UNINDEXED,content,tokenize='unicode61')"
        )
        alternate = catalog(scratch)
        if alternate <= objects:
            return objects - alternate
    raise ValueError("Unrecognized legacy index")


def required_tables(version: int, tables: set[str]) -> set[str]:
    if version <= 1:
        return EXPERIMENTS
    if version <= 3:
        return LIBRARY
    if version < 8:
        tables = tables - V8_TABLES
    if version < 7:
        tables = tables - V7_TABLES
    if version < 6:
        tables = tables - V6_TABLES
    return tables - V5_TABLES if version == 4 else tables


def checked_tables(source: sqlite3.Connection, clean: sqlite3.Connection, version: int) -> set[str]:
    """No DDL from the source is ever evaluated on the destination."""
    incoming = catalog(source)
    current = catalog(clean)
    known = {name for kind, name, *_ in current if kind == "table"}
    if version < 5 and any(name == "research_index" for _, name, *_ in incoming):
        incoming = discard_old_index(incoming)
    if version == 2:
        current = {
            (kind, name, owner, sql.replace(",favoriteINTEGERNOTNULLDEFAULT0)", ")"))
            if name == "papers"
            else (kind, name, owner, sql)
            for kind, name, owner, sql in current
        }
    present = {name for kind, name, *_ in incoming if kind == "table"}
    if not incoming <= current or not required_tables(version, known) <= present:
        raise ValueError("Missing or unrecognized ResearchFlow objects")
    return known & present


def schema_version(db: sqlite3.Connection) -> int:
    version = db.execute("PRAGMA user_version").fetchone()[0]
    if not 0 <= version <= CURRENT:
        raise ValueError("Unsupported backup version")
    return version
