"""Add source snapshots, analysis context, training provenance and plot styles."""

import sqlite3


def upgrade(db: sqlite3.Connection) -> None:
    from ..plots.schema import ensure_styles
    from ..remote.store import SCHEMA
    from ..services.document_history import ensure_document_history

    ensure_styles(db)
    ensure_document_history(db)
    db.execute("""CREATE TABLE IF NOT EXISTS analysis_details(
        analysis_id INTEGER PRIMARY KEY REFERENCES analyses(id) ON DELETE CASCADE,
        project_id INTEGER REFERENCES projects(id) ON DELETE SET NULL,
        details TEXT NOT NULL)""")
    # The scratch index now lives only for the duration of the request.
    db.execute("DROP TABLE IF EXISTS research_index")
    for statement in SCHEMA:
        db.execute(statement)
