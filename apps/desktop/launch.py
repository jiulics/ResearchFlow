"""Start ResearchFlow on loopback, with an optional Windows WebView2 window."""

import argparse
import os
import socket
import sys
import tempfile
import threading
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

import uvicorn


def load_app():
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
def local_server(app, port):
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


def desktop(url, smoke_test):
    import webview

    webview.settings["ALLOW_DOWNLOADS"] = True
    window = webview.create_window(
        "研流 · ResearchFlow",
        url,
        width=1350,
        height=900,
        min_size=(880, 620),
        hidden=smoke_test,
        background_color="#F6F8FC",
    )
    loaded = threading.Event()

    def wait_for(expression):
        for _ in range(100):
            if window.evaluate_js(expression):
                return True
            time.sleep(0.1)
        return False

    def check_window():
        try:
            if not window.events.loaded.wait(25):
                return
            if not wait_for("!!document.querySelector('#load-samples:not(:disabled)')"):
                return
            window.evaluate_js("document.querySelector('#load-samples').click()")
            if not wait_for(
                "['0.7030','0.5916'].every(v => Array.from("
                "document.querySelectorAll('[data-source-id]')).some(b=>b.innerText.includes(v)))"
            ):
                return
            window.evaluate_js("document.querySelector('[data-source-id]').click()")
            if wait_for(
                "document.querySelector('#source-line')?.textContent.includes('75')"
            ):
                loaded.set()
        finally:
            window.destroy()

    webview.start(
        check_window if smoke_test else None, gui="edgechromium", private_mode=True
    )
    if smoke_test and not loaded.is_set():
        raise RuntimeError("The WebView2 window did not render the workbench.")


def main():
    parser = argparse.ArgumentParser(description="ResearchFlow")
    parser.add_argument("--serve", action="store_true", help="Use an external browser")
    parser.add_argument(
        "--port", type=int, default=0, help="Loopback port, defaults to a free port"
    )
    parser.add_argument(
        "--temporary", action="store_true", help="Use a fresh disposable database"
    )
    parser.add_argument(
        "--smoke-test", action="store_true", help="Render a hidden test window"
    )
    args = parser.parse_args()
    if args.serve and args.smoke_test:
        parser.error("Use either --serve or --smoke-test")
    isolated = args.temporary or args.smoke_test
    with (
        tempfile.TemporaryDirectory(prefix="researchflow-")
        if isolated
        else nullcontext() as tmp
    ):
        if tmp:
            os.environ["RESEARCHFLOW_DB"] = str(Path(tmp) / "temporary.sqlite3")
        with local_server(load_app(), args.port) as (url, thread):
            if args.serve:
                print(f"ResearchFlow · {url}", flush=True)
                try:
                    while thread.is_alive():
                        thread.join(0.5)
                except KeyboardInterrupt:
                    pass
            else:
                desktop(url, args.smoke_test)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        if "--smoke-test" in sys.argv and getattr(sys, "frozen", False):
            sys.exit(1)
        raise
