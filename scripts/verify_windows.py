"""Isolated acceptance checks for the packaged service, shell and optional NSIS installation."""

import json
import socket
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import ProxyHandler, Request, build_opener

from verify_assets_windows import verify_assets
from verify_example_windows import verify_example
from verify_webview_windows import runner_temp, verify_window
from windows_test_profile import InstalledUser, install_directory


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


def http_checks(
    port: int, secret: str, expected_runs: tuple[str, ...] = (), *, current: bool = True
) -> None:
    url = f"http://127.0.0.1:{port}"
    opener = build_opener(ProxyHandler({}))
    with opener.open(url, timeout=10) as root:
        index = root.read()
        if b'id="app"' not in index:
            raise RuntimeError("Missing packaged workbench")
    if current:
        verify_assets(port, index)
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
        if tuple(sorted(item["name"] for item in json.load(result))) != expected_runs:
            raise RuntimeError("The installed service did not reopen the expected synthetic runs")


def check_project(port: int, secret: str, expected: dict | None) -> dict:
    url = f"http://127.0.0.1:{port}/api/projects"
    headers = {"X-ResearchFlow-Session": secret, "Content-Type": "application/json"}
    opener = build_opener(ProxyHandler({}))
    if expected is None:
        payload = json.dumps({"name": "Synthetic reinstall test", "description": "重装验收"})
        with opener.open(Request(url, payload.encode(), headers), timeout=15) as response:
            expected = json.load(response)
    with opener.open(Request(url, headers=headers), timeout=15) as response:
        if json.load(response) != [expected]:
            raise RuntimeError("Synthetic project changed or disappeared during installation")
    return expected


def verify_service(
    executable: Path, user: InstalledUser | None = None, expected: dict | None = None
) -> dict | None:
    args = [str(executable), "--desktop"]
    context = user.launch() if user else {}
    if user is None:
        args.append("--temporary")
    with subprocess.Popen(
        args, stdin=subprocess.PIPE, stdout=subprocess.PIPE, **context
    ) as process:
        try:
            port, secret = read_ready(process)
            http_checks(port, secret)
            if user is None:
                verify_example(port, secret)
            else:
                expected = check_project(port, secret, expected)
        finally:
            process.stdin.close()
            try:
                code = process.wait(timeout=20)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
    if code:
        raise RuntimeError(f"Sidecar returned exit code {code}")
    with socket.socket() as check:
        check.settimeout(1)
        if check.connect_ex(("127.0.0.1", port)) == 0:
            raise RuntimeError("Sidecar retained its listening port after EOF")
    print("Packaged service passed session, database and shutdown checks.")
    return expected


def verify_shell(folder: Path, user: InstalledUser | None = None) -> None:
    # The shell returns success only after tracing a real record and reaping its child.
    context = user.launch() if user else {}
    subprocess.run(
        [str(folder / "researchflow.exe"), "--smoke-test"], check=True, timeout=180, **context
    )


def verify_notices(target: Path) -> None:
    from notices.bundle import FOLDER, PROJECT_FILES, digest_file
    from notices.ocr import verify_ocr_assets

    folder = target / "_internal" / FOLDER
    for name in (*PROJECT_FILES, "SOURCES.md", "COMPONENTS.tsv", "MISSING.tsv"):
        if not (folder / name).is_file():
            raise RuntimeError(f"NSIS did not install {name}")
    items = json.loads((folder / "manifest.json").read_text("utf-8"))["components"]
    digests = {text["sha256"] for entry in items for text in entry["texts"]}
    if not digests or any(digest_file(folder / "texts" / f"{sha}.txt") != sha for sha in digests):
        raise RuntimeError("Installed notices failed integrity verification")
    verify_ocr_assets(target / "_internal" / "web", items)
    print(f"Verified {len(items)} bundled notices with {len(digests)} distinct texts.")


def verify_reinstall(command: str, target: Path, user: InstalledUser) -> None:
    verify_notices(target)
    service = target / "researchflow-service.exe"
    project = verify_service(service, user)
    if not project or not user.database.is_file():
        raise RuntimeError("Installed service did not persist the synthetic project")
    verify_shell(target, user)
    first_window = verify_window(target)
    # Prove the installer actually repaired this disposable installation.
    index = target / "_internal" / "web" / "index.html"
    original = index.read_bytes()
    index.unlink()
    subprocess.run(command, cwd=target.parent, check=True, timeout=300)
    if index.read_bytes() != original or not user.database.is_file():
        raise RuntimeError("Reinstallation failed to restore assets or retain the database")
    verify_notices(target)
    verify_service(service, user, project)
    verify_shell(target, user)
    verify_window(target, first_window)
    print("NSIS same-version reinstallation preserved the synthetic project.")


def verify_installation(installer: Path) -> None:
    # NSIS performs a per-user registration. Run on a fresh Windows test machine.
    with tempfile.TemporaryDirectory(prefix="rf-install-研流 ", dir=runner_temp()) as tmp:
        target = install_directory(Path(tmp).resolve(strict=True))
        user = InstalledUser(target.parent / "服务 用户")
        # NSIS requires /D to be the final argument and the directory to be unquoted.
        command = subprocess.list2cmdline([str(installer), "/S"]) + f" /D={target}"
        subprocess.run(command, cwd=target.parent, check=True, timeout=300)
        try:
            verify_reinstall(command, target, user)
        finally:
            uninstall = target / "uninstall.exe"
            if not uninstall.is_file():
                raise RuntimeError("The NSIS uninstaller was not created")
            # _?= runs the uninstaller in place so its caller can wait for cleanup.
            command = subprocess.list2cmdline([str(uninstall), "/S"]) + f" _?={target}"
            subprocess.run(command, cwd=target.parent, check=True, timeout=180)
            if (target / "researchflow.exe").exists() or (
                target / "researchflow-service.exe"
            ).exists():
                raise RuntimeError("Application executables remained after uninstall")
        if not user.database.is_file():
            raise RuntimeError("Synthetic database was removed by uninstallation")
    print("NSIS installation, startup and uninstallation checks passed.")
