"""Private, time-limited staging for large local backups, owned by one app process."""

import asyncio
import sqlite3
from collections.abc import Iterator
from contextlib import asynccontextmanager, contextmanager
from dataclasses import dataclass, field
from hashlib import file_digest
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import Lock
from time import monotonic

from fastapi import HTTPException

from ..store import database_path
from .backup_transfer import Upload, prepare

CHUNK = 4 * 1024**2
MAX_TRANSFER = 8 * 1024**3
IDLE = 600


def checksum(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


@dataclass
class Transfer:
    size: int
    owner: Path = field(default_factory=database_path)
    folder: TemporaryDirectory = field(
        default_factory=lambda: TemporaryDirectory(prefix="researchflow-staging-")
    )
    expires: float = field(default_factory=lambda: monotonic() + IDLE)
    active: bool = False
    received: int = 0
    sealed: str = ""
    metadata: dict = field(default_factory=dict)

    @property
    def source(self):
        return Path(self.folder.name) / "source.sqlite3"

    @property
    def prepared(self):
        return Path(self.folder.name) / "verified.sqlite3"

    def append(self, offset: int, chunk: bytes) -> int:
        if self.sealed or offset != self.received:
            raise HTTPException(409, "传输进度已变化，请重新选择备份。")
        if offset + len(chunk) > self.size:
            raise HTTPException(413, "文件块超出备份声明的大小。")
        with self.source.open("ab") as file:
            self.received += file.write(chunk)
        return self.received

    def preview(self):
        if self.received != self.size:
            raise HTTPException(409, "请等待读取完整个备份。")
        if not self.sealed:
            data = Upload(self.source, self.prepared, self.size, checksum(self.source))
            self.metadata = prepare(data)
            self.sealed = checksum(self.prepared)
            self.source.unlink()
        return self.metadata


class Transfers:
    def __init__(self):
        self.lock = Lock()
        self.pending: dict[str, Transfer] = {}

    def add(self, size: int) -> str:
        self.discard_expired()
        with self.lock:
            key = token_urlsafe(24)
            self.pending[key] = Transfer(size)
            return key

    def discard_expired(self, closing=False):
        with self.lock:
            remove = [
                key
                for key, item in self.pending.items()
                if not item.active and (closing or monotonic() >= item.expires)
            ]
            expired = [self.pending.pop(key) for key in remove]
        for item in expired:
            item.folder.cleanup()

    @contextmanager
    def acquire(self, key: str, *, finish=False) -> Iterator[Transfer]:
        self.discard_expired()
        with self.lock:
            item = self.pending.get(key)
            if not item or item.owner != database_path():
                raise HTTPException(410, "备份预检已过期，请重新选择文件。")
            if item.active:
                raise HTTPException(409, "正在处理上一次请求。")
            item.active = True
        try:
            yield item
        except (OSError, ValueError, TypeError, sqlite3.DatabaseError):
            finish = True
            raise
        finally:
            with self.lock:
                item.active = False
                item.expires = monotonic() + IDLE
                if finish:
                    self.pending.pop(key, None)
            if finish:
                item.folder.cleanup()

    async def expire_idle(self):
        while True:
            await asyncio.sleep(60)
            await asyncio.to_thread(self.discard_expired)

    @asynccontextmanager
    async def lifetime(self):
        task = asyncio.create_task(self.expire_idle())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            self.discard_expired(closing=True)
