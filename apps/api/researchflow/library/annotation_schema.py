"""Reader tags and original PDF coordinates copied across document versions."""

ANNOTATION_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS annotation_tags (
        annotation_id INTEGER NOT NULL REFERENCES annotations(id) ON DELETE CASCADE,
        tag_id INTEGER NOT NULL REFERENCES tags(id) ON DELETE CASCADE,
        PRIMARY KEY (annotation_id, tag_id)) WITHOUT ROWID""",
    "CREATE INDEX IF NOT EXISTS ix_annotation_tag ON annotation_tags(tag_id)",
    """CREATE TABLE IF NOT EXISTS annotation_origins (
        annotation_id INTEGER PRIMARY KEY REFERENCES annotations(id) ON DELETE CASCADE,
        source_id INTEGER REFERENCES annotations(id) ON DELETE SET NULL,
        version_id INTEGER NOT NULL REFERENCES paper_versions(id) ON DELETE CASCADE,
        page INTEGER NOT NULL, rects TEXT NOT NULL)""",
]
