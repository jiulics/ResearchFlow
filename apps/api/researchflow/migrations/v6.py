"""Link local research resources and store observations of external processes."""

import sqlite3


def upgrade(db: sqlite3.Connection) -> None:
    from ..library.annotation_schema import ANNOTATION_SCHEMA
    from ..remote.watch_store import WATCH_SCHEMA
    from ..workspace.project_schema import PROJECT_SCHEMA

    for statement in (*WATCH_SCHEMA, *PROJECT_SCHEMA, *ANNOTATION_SCHEMA):
        db.execute(statement)
