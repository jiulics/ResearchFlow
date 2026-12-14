"""Rebuild a portable backup from data rows using a fresh, locally defined schema."""

import sqlite3
from collections.abc import Iterator
from contextlib import closing, contextmanager
from dataclasses import dataclass
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory

from fastapi import HTTPException, UploadFile

from ..middleware import MAX_FILE_BYTES
from ..migrations import CURRENT, connect, snapshots
from .backup_records import validate_records
from .backup_schema import checked_tables, read_only, schema_version


@dataclass(frozen=True)
class Upload:
    source: Path
    prepared: Path
    size: int
    digest: str


@contextmanager
def receive(file: UploadFile) -> Iterator[Upload]:
    with TemporaryDirectory(prefix="researchflow-import-") as folder:
        path = Path(folder) / "input.sqlite3"
        digest = sha256()
        length = 0
        with path.open("xb") as stream:
            while chunk := file.file.read(1024 * 1024):
                length += len(chunk)
                if length > MAX_FILE_BYTES:
                    raise HTTPException(413, "请选择 100 MiB 以内的工作库备份。")
                digest.update(chunk)
                stream.write(chunk)
        if not length:
            raise HTTPException(422, "备份文件为空。")
        yield Upload(path, path.with_name("rebuilt.sqlite3"), length, digest.hexdigest())


def copy_rows(source: sqlite3.Connection, clean: sqlite3.Connection, table: str) -> None:
    # Table names have been intersected with the trusted schema. Only data crosses this boundary.
    allowed = [row[1] for row in clean.execute(f'PRAGMA table_info("{table}")')]
    present = {row[1] for row in source.execute(f'PRAGMA table_info("{table}")')}
    fields = [name for name in allowed if name in present]
    if len(fields) != len(present):
        raise ValueError("Unknown column")
    columns = ",".join(f'"{name}"' for name in fields)
    placeholders = ",".join("?" for _ in fields)
    rows = source.execute(f'SELECT {columns} FROM "{table}"')
    clean.executemany(f'INSERT INTO "{table}" ({columns}) VALUES ({placeholders})', rows)


def counts(db: sqlite3.Connection) -> dict:
    queries = {
        "projects": "projects WHERE deleted_at IS NULL",
        "papers": "papers WHERE deleted_at IS NULL",
        "runs": "runs",
        "reports": "documents WHERE kind='report'",
        "notes": "documents WHERE kind='note'",
    }
    return {
        name: db.execute("SELECT COUNT(*) FROM " + query).fetchone()[0]
        for name, query in queries.items()
    }


def prepare(upload: Upload) -> dict:
    with connect(upload.prepared):
        pass
    with (
        read_only(upload.source) as source,
        closing(sqlite3.connect(upload.prepared)) as clean,
        clean,
    ):
        version = schema_version(source)
        tables = checked_tables(source, clean, version)
        snapshots.inspect(source)
        clean.execute("PRAGMA foreign_keys=ON")
        clean.execute("BEGIN")
        clean.execute("PRAGMA defer_foreign_keys=ON")
        for table in sorted(tables - {"sqlite_sequence"}):
            copy_rows(source, clean, table)
        clean.execute("DELETE FROM sqlite_sequence")
        copy_rows(source, clean, "sqlite_sequence")
        clean.execute("UPDATE model_config SET key_id=''")
        snapshots.inspect(clean)
        validate_records(clean)
        return {
            "version": version,
            "current_version": CURRENT,
            "size": upload.size,
            "sha256": upload.digest,
            "counts": counts(clean),
        }
