"""Host the workbench and API on the same loopback socket."""

import os
import socket
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import uvicorn
from fastapi import FastAPI


def load_app() -> FastAPI:
    if getattr(sys, "frozen", False):
        web = Path(sys._MEIPASS) / "web"
    else:
        apps = Path(__file__).resolve().parents[1]
        sys.path.insert(0, str(apps / "api"))
        web = apps / "web" / "dist"
    if not (web / "index.html").is_file():
        raise RuntimeError("Missing web build. Run npm --prefix apps/web run build.")
    os.environ["RESEARCHFLOW_WEB_DIR"] = str(web)
    from researchflow.main import app

    return app


@contextmanager
def local_server(app: FastAPI, port: int) -> Iterator[tuple[str, threading.Thread]]:
    # Keep the socket bound while handing it to uvicorn, including when port=0.
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as listener:
        listener.bind(("127.0.0.1", port))
        port = listener.getsockname()[1]
        config = uvicorn.Config(
            app,
            host="127.0.0.1",
            port=port,
            access_log=False,
            log_config=None,
            proxy_headers=False,
            ws="none",
            loop="asyncio",
            http="h11",
        )
        server = uvicorn.Server(config)
        thread = threading.Thread(
            target=server.run,
            kwargs={"sockets": [listener]},
            name="local-api",
            daemon=True,
        )
        thread.start()
        try:
            timeout = time.monotonic() + 20
            while not server.started:
                if not thread.is_alive() or time.monotonic() > timeout:
                    raise RuntimeError("ResearchFlow API failed to start.")
                time.sleep(0.04)
            yield f"http://127.0.0.1:{port}/", thread
        finally:
            server.should_exit = True
            thread.join(timeout=10)
