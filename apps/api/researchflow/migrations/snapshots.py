"""Local SQLite snapshots. Only filenames created by this application can be restored."""

import re
import sqlite3
from contextlib import closing
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

NAME = re.compile(r"(?:upgrade|manual|restore)-\d{8}T\d{12}Z\.sqlite3")
BACKUP_FOLDER = "backups"


def inspect(db: sqlite3.Connection) -> None:
    if db.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
        raise ValueError("SQLite 数据库完整性检查失败")
    if db.execute("PRAGMA foreign_key_check").fetchone():
        raise ValueError("数据库存在无效关联")
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if not {"runs", "observations"}.issubset(tables):
        raise ValueError("没有找到完整的实验记录表")
    _check_files(db, tables)
    if "document_versions" in tables:
        _check_versions(db)
    if db.execute("""SELECT id FROM runs WHERE row_count != (
        SELECT COUNT(*) FROM observations WHERE run_id=runs.id) LIMIT 1""").fetchone():
        raise ValueError("实验轮次记录数量不匹配")


def _check_files(db: sqlite3.Connection, tables: set[str]) -> None:
    for table in ("runs", "paper_versions", "attachments"):
        if table not in tables:
            continue
        for key, digest, content in db.execute(f"SELECT id,sha256,content FROM {table}"):
            if sha256(content).hexdigest() != digest:
                raise ValueError(f"{table} #{key} 的文件校验失败")


def _check_versions(db: sqlite3.Connection) -> None:
    query = "SELECT document_id,version,sha256,snapshot FROM document_versions"
    for key, version, digest, snapshot in db.execute(query):
        if not isinstance(snapshot, str) or sha256(snapshot.encode()).hexdigest() != digest:
            raise ValueError(f"文档 #{key} 的第 {version} 版校验失败")


def directory(database: Path) -> Path:
    # Databases in the same parent directory must never share a restore catalogue.
    return database.parent / BACKUP_FOLDER / database.name


def find(database: Path, name: str) -> Path:
    candidate = directory(database) / name
    if not NAME.fullmatch(name) or candidate.is_symlink() or not candidate.is_file():
        raise FileNotFoundError("未找到指定备份")
    return candidate


def describe(path: Path) -> dict:
    stat = path.stat()
    return {
        "name": path.name,
        "size": stat.st_size,
        "created_at": datetime.fromtimestamp(stat.st_mtime, UTC).isoformat(),
    }


def backup(source: sqlite3.Connection, database: Path, reason: str) -> Path:
    folder = directory(database)
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%fZ")
    path = folder / f"{reason}-{stamp}.sqlite3"
    temp = path.with_suffix(".tmp")
    try:
        with closing(sqlite3.connect(temp)) as target:
            source.backup(target)
            inspect(target)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    return path
