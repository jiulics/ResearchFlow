"""Exercise the same pytest journey with four distinct API and Chromium processes.

Build apps/web and install tests/browser's Playwright + Chromium first. From the repository root:
uv run --project apps/api --locked python tests/integration/workspace_journey.py
"""

import argparse
import os
import subprocess
import sys
from contextlib import contextmanager
from multiprocessing import get_context
from pathlib import Path
from tempfile import TemporaryDirectory

import httpx

ROOT = Path(__file__).resolve().parents[2]
APPS = ROOT / "apps"
BROWSER = Path(__file__).with_suffix(".mjs")


def serve(db, web, pipe):
    os.environ.update(RESEARCHFLOW_DB=str(db), RESEARCHFLOW_WEB_DIR=str(web))
    sys.path[:0] = [str(APPS / "api"), str(APPS / "desktop")]
    from local_server import local_server

    from researchflow.main import create_app

    with pipe, local_server(create_app(), 0) as (url, _thread):
        pipe.send(url)
        pipe.recv()


@contextmanager
def live(db, web):
    runtime = get_context("spawn")
    control, child = runtime.Pipe()
    server = runtime.Process(target=serve, args=(db, web, child))
    server.start()
    child.close()
    try:
        if not control.poll(60):
            raise TimeoutError("Local API startup timed out")
        url = control.recv()
        print(f"{db.parent.name} | API {server.pid} | {url}", flush=True)
        with httpx.Client(base_url=url, trust_env=False, timeout=30) as session:
            yield session
            digest = session.get("/api/documents/2/versions/1").json()["sha256"]
            subprocess.run(["node", BROWSER, url, digest], check=True, timeout=90)
    finally:
        if server.is_alive():
            control.send("stop")
        control.close()
        server.join(20)
        if server.is_alive():
            server.terminate()
            server.join()
    assert server.exitcode == 0


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--web-dir", type=Path, default=APPS / "web" / "dist")
    web = parser.parse_args().web_dir.resolve()
    if not (web / "index.html").is_file():
        parser.error("Build the workbench with npm --prefix apps/web run build")
    sys.path.insert(0, str(APPS / "api"))
    from tests.test_workspace_journey import journey

    with TemporaryDirectory(prefix="rf-journey-") as root:
        journey(lambda device: live(Path(root) / device / "workspace.db", web))
    print("Verified original and restored workspaces before and after restart.")


if __name__ == "__main__":
    main()
