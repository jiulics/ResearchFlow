"""In-process sample sessions own disposable files independent of the personal library."""

from contextlib import contextmanager
from dataclasses import dataclass, field
from pathlib import Path
from secrets import token_urlsafe
from tempfile import TemporaryDirectory
from threading import RLock

from fastapi import Request
from fastapi.responses import JSONResponse

from ..workspace.scope import example_path

HEADER = "X-ResearchFlow-Example"


@dataclass
class Example:
    folder: TemporaryDirectory = field(
        default_factory=lambda: TemporaryDirectory(prefix="researchflow-example-")
    )
    links: dict = field(default_factory=dict)
    users: int = 0
    closed: bool = False

    @property
    def path(self):
        return Path(self.folder.name) / "example.sqlite3"


class Sessions:
    def __init__(self):
        self.lock = RLock()
        self.open: dict[str, Example] = {}

    def register(self, example: Example) -> str:
        with self.lock:
            key = token_urlsafe(24)
            self.open[key] = example
            return key

    def close(self, key):
        with self.lock:
            item = self.open.pop(key, None)
            if item:
                item.closed = True
                if not item.users:
                    item.folder.cleanup()

    def shutdown(self):
        for key in list(self.open):
            self.close(key)

    @contextmanager
    def use(self, key):
        with self.lock:
            item = self.open.get(key)
            if item:
                item.users += 1
        if not item:
            yield None
            return
        token = example_path.set(item.path)
        try:
            yield item
        finally:
            example_path.reset(token)
            with self.lock:
                item.users -= 1
                if item.closed and not item.users:
                    item.folder.cleanup()


def local_only(request: Request) -> bool:
    path = request.url.path.rstrip("/")
    if path.startswith(("/api/work/", "/api/bibliography/lookup", "/api/capture/")):
        return False
    if request.method in {"GET", "HEAD"}:
        return True
    if path.startswith(("/api/servers", "/api/model", "/api/backups", "/api/updates")):
        return False
    return not path.endswith("/translate")


async def route_example(request: Request, call_next):
    key = request.headers.get(HEADER)
    if key is None:
        return await call_next(request)
    with request.app.state.examples.use(key) as example:
        if not example:
            return JSONResponse({"detail": "示例已结束，请退出示例或重新开始。"}, status_code=410)
        request.state.example = example
        if not local_only(request):
            return JSONResponse(
                {"detail": "请退出临时示例后在个人工作区使用这项功能。"}, status_code=409
            )
        return await call_next(request)
