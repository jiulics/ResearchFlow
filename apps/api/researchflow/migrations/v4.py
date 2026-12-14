"""Create research resource tables when upgrading an existing v1-v3 workspace."""

from alembic.operations import Operations


def upgrade(op: Operations) -> None:
    # Import once the application modules have been loaded. The old preview
    # created some tables lazily, so all creation statements are idempotent.
    from ..library.schema import SCHEMA as collections
    from ..plots.schema import SCHEMA as plots
    from ..remote.history import TABLE as samples
    from ..remote.store import SCHEMA as remote
    from ..services.database import TABLES as research

    for statement in (*collections, *remote, samples, *research, plots):
        op.execute(statement)
