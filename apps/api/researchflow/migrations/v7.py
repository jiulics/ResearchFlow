"""Keep a reference's publicly linked PDFs separate from its uploaded versions."""

import sqlite3


def upgrade(db: sqlite3.Connection) -> None:
    from ..services.capture_schema import CAPTURE_SCHEMA

    for statement in CAPTURE_SCHEMA:
        db.execute(statement)
