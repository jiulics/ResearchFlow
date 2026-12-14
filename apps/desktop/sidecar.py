"""Private service entry point. Browsers use launch.py --serve instead."""

import os
import secrets
import sys
import tempfile
from contextlib import nullcontext
from pathlib import Path

from capture import dispatch_capture

HANDSHAKE = b"researchflow-v1\n"


def bind_session(app, secret: str) -> None:
    from fastapi import Request
    from fastapi.responses import JSONResponse

    @app.middleware("http")
    async def desktop_session(request: Request, call_next):
        if request.url.path.startswith("/api/"):
            presented = request.headers.get("x-researchflow-session", "")
            if not secrets.compare_digest(presented.encode(), secret.encode()):
                return JSONResponse({"detail": "桌面会话无效"}, status_code=403)
        response = await call_next(request)
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self' 'wasm-unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: blob:; font-src 'self' data:; worker-src 'self' blob:; "
            "connect-src 'self' blob:; frame-src 'self' blob:; "
            "object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
        )
        return response


def serve(temporary: bool) -> int:
    # A console double-click must never start a service with access to the user's data.
    if sys.stdin.isatty() or sys.stdin.buffer.readline(32) != HANDSHAKE:
        return 2
    if sys.platform == "win32":
        # NumPy's Windows runtime inspects stdin during its first import.
        # Do this before the lifetime pipe blocks in read(), or plots can hang.
        import numpy  # noqa: F401

    from local_server import load_app, local_server

    with tempfile.TemporaryDirectory(prefix="rf-shell-") if temporary else nullcontext() as tmp:
        if tmp:
            os.environ["RESEARCHFLOW_DB"] = str(Path(tmp) / "temporary.sqlite3")
        app = load_app()
        secret = secrets.token_hex(32)
        bind_session(app, secret)
        with local_server(app, 0) as (url, _thread):
            # Only the port goes into the URL. The secret stays on the private pipe.
            port = url.removesuffix("/").rsplit(":", 1)[1]
            print(f"READY {port} {secret}", flush=True)
            # Closing the private pipe ends this session even if the parent crashes.
            sys.stdin.buffer.read(1)
    return 0


def main(args: list[str]) -> int:
    if args in (["--desktop"], ["--desktop", "--temporary"]):
        return serve("--temporary" in args)
    return dispatch_capture(args)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
