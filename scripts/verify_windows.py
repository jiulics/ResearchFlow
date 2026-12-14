"""Isolated acceptance checks for the packaged service, shell and optional NSIS installation."""

import json
import socket
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener


def read_ready(process: subprocess.Popen) -> tuple[int, str]:
    process.stdin.write(b"researchflow-v1\n")
    process.stdin.flush()
    with ThreadPoolExecutor(max_workers=1) as pool:
        try:
            line = pool.submit(process.stdout.readline).result(timeout=90)
        except TimeoutError:
            process.kill()
            raise
    tokens = line.decode("ascii").split()
    if len(tokens) != 3 or tokens[0] != "READY" or len(tokens[2]) != 64:
        raise RuntimeError("The packaged sidecar did not complete its handshake")
    return int(tokens[1]), tokens[2]


def http_checks(port: int, secret: str) -> None:
    url = f"http://127.0.0.1:{port}"
    opener = build_opener(ProxyHandler({}))
    with opener.open(url, timeout=10) as root:
        if b'id="app"' not in root.read():
            raise RuntimeError("Missing packaged workbench")
    for headers in ({}, {"X-ResearchFlow-Session": "invalid"}):
        try:
            with opener.open(Request(url + "/api/runs", headers=headers), timeout=10):
                raise RuntimeError("Unauthenticated API request succeeded")
        except HTTPError as exc:
            if exc.code != 403:
                raise
            exc.close()
    request = Request(url + "/api/runs", headers={"X-ResearchFlow-Session": secret})
    with opener.open(request, timeout=30) as result:
        if json.load(result) != []:
            raise RuntimeError("Expected a clean temporary database")


def verify_service(executable: Path) -> None:
    with subprocess.Popen(
        [str(executable), "--desktop", "--temporary"], stdin=subprocess.PIPE, stdout=subprocess.PIPE
    ) as process:
        try:
            port, secret = read_ready(process)
            http_checks(port, secret)
        finally:
            process.stdin.close()
            try:
                code = process.wait(timeout=20)
            except TimeoutError:
                process.kill()
                raise
    if code:
        raise RuntimeError(f"Sidecar returned exit code {code}")
    with socket.socket() as check:
        check.settimeout(1)
        if check.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError("Sidecar retained its listening port after EOF")
    print("Packaged service passed session, database and shutdown checks.")


def verify_shell(folder: Path) -> None:
    # The shell returns success only after tracing a real record and reaping its child.
    subprocess.run([str(folder / "researchflow.exe"), "--smoke-test"], check=True, timeout=180)


def verify_installation(installer: Path) -> None:
    # NSIS performs a per-user registration. Run on a fresh Windows test machine.
    with tempfile.TemporaryDirectory(prefix="rf-install-") as tmp:
        target = Path(tmp) / "ResearchFlow"
        # NSIS requires /D to be the final argument and the directory to be unquoted.
        command = subprocess.list2cmdline([str(installer), "/S"]) + f" /D={target}"
        subprocess.run(command, check=True, timeout=300)
        try:
            verify_service(target / "researchflow-service.exe")
            verify_shell(target)
        finally:
            uninstall = target / "uninstall.exe"
            if not uninstall.is_file():
                raise RuntimeError("The NSIS uninstaller was not created")
            # _?= runs the uninstaller in place so its caller can wait for cleanup.
            command = subprocess.list2cmdline([str(uninstall), "/S"]) + f" _?={target}"
            subprocess.run(command, check=True, timeout=180)
            if (target / "researchflow.exe").exists() or (
                target / "researchflow-service.exe"
            ).exists():
                raise RuntimeError("Application executables remained after uninstall")
    print("NSIS installation, startup and uninstallation checks passed.")
