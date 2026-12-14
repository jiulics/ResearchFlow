"""Command line entry point for the Windows application and browser server."""

import argparse
import os
import sys
import tempfile
from contextlib import nullcontext
from pathlib import Path

from local_server import load_app, local_server
from window import open_window


def main() -> None:
    parser = argparse.ArgumentParser(description="ResearchFlow")
    parser.add_argument("--serve", action="store_true", help="Use an external browser")
    parser.add_argument(
        "--port", type=int, default=0, help="Loopback port, defaults to a free port"
    )
    parser.add_argument("--temporary", action="store_true", help="Use a fresh disposable database")
    parser.add_argument("--smoke-test", action="store_true", help="Render a hidden test window")
    args = parser.parse_args()
    if args.serve and args.smoke_test:
        parser.error("Use either --serve or --smoke-test")
    isolated = args.temporary or args.smoke_test
    with tempfile.TemporaryDirectory(prefix="researchflow-") if isolated else nullcontext() as tmp:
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
                open_window(url, args.smoke_test)


if __name__ == "__main__":
    try:
        main()
    except Exception:
        if "--smoke-test" in sys.argv and getattr(sys, "frozen", False):
            sys.exit(1)
        raise
