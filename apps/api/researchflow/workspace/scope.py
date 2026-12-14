"""Choose a temporary example database for one request and its worker thread."""

from contextvars import ContextVar
from pathlib import Path

example_path: ContextVar[Path | None] = ContextVar("example_path", default=None)
