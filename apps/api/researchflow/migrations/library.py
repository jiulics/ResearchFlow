"""Version 2 adds projects, references, immutable files and page-specific annotations."""

from alembic.operations import Operations

TABLES = {
    "projects": """
      name TEXT NOT NULL, description TEXT NOT NULL, color TEXT NOT NULL,
      archived INTEGER NOT NULL DEFAULT 0, deleted_at TEXT, created_at TEXT, updated_at TEXT""",
    "tags": "name TEXT NOT NULL COLLATE NOCASE UNIQUE, color TEXT NOT NULL",
    "folders": "name TEXT NOT NULL, parent_id INTEGER REFERENCES folders(id) ON DELETE SET NULL",
    "papers": """
      title TEXT NOT NULL, authors TEXT NOT NULL, year INTEGER, doi TEXT COLLATE NOCASE,
      journal TEXT, arxiv_id TEXT COLLATE NOCASE, abstract TEXT, url TEXT, notes TEXT,
      status TEXT NOT NULL, page INTEGER NOT NULL DEFAULT 1, version_id INTEGER,
      deleted_at TEXT, created_at TEXT, updated_at TEXT""",
    "paper_versions": """
      paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
      filename TEXT NOT NULL, sha256 TEXT UNIQUE NOT NULL, content BLOB NOT NULL,
      page_count INTEGER NOT NULL, created_at TEXT NOT NULL""",
    "attachments": """
      paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
      filename TEXT NOT NULL, sha256 TEXT NOT NULL, content BLOB NOT NULL,
      content_type TEXT NOT NULL, created_at TEXT NOT NULL, UNIQUE(paper_id,sha256)""",
    "annotations": """
      paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
      version_id INTEGER REFERENCES paper_versions(id) ON DELETE CASCADE,
      page INTEGER NOT NULL, kind TEXT NOT NULL, quote TEXT NOT NULL, text TEXT NOT NULL,
      color TEXT NOT NULL, rects TEXT NOT NULL, created_at TEXT, updated_at TEXT""",
}
LINKS = [
    ("project", "run"),
    ("project", "tag"),
    ("paper", "project"),
    ("paper", "folder"),
    ("paper", "tag"),
    ("paper", "run"),
]


def upgrade(op: Operations) -> None:
    for name, columns in TABLES.items():
        op.execute(f"CREATE TABLE {name} (id INTEGER PRIMARY KEY AUTOINCREMENT,{columns})")
    for owner, target in LINKS:
        op.execute(f"""CREATE TABLE {owner}_{target}s (
            {owner}_id INTEGER REFERENCES {owner}s(id) ON DELETE CASCADE,
            {target}_id INTEGER REFERENCES {target}s(id) ON DELETE CASCADE,
            PRIMARY KEY ({owner}_id, {target}_id)) WITHOUT ROWID""")
        op.execute(f"CREATE INDEX ix_{owner}_{target} ON {owner}_{target}s ({target}_id)")
    op.execute("CREATE INDEX ix_versions_paper ON paper_versions(paper_id)")
    op.execute("CREATE INDEX ix_annotations_paper ON annotations(paper_id,version_id)")
    for key in ("doi", "arxiv_id"):
        op.execute(f"CREATE INDEX ix_papers_{key} ON papers({key})")
