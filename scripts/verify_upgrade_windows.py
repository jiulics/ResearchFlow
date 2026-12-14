"""Install the pinned public baseline and upgrade it on a disposable Windows runner."""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, Request, build_opener, urlopen

from verify_windows import check_project, http_checks, read_ready, verify_shell

BASE_URL = (
    "https://github.com/jiulics/ResearchFlow/releases/download/v0.2.0/"
    "ResearchFlow_0.2.0_x64-setup.exe"
)
BASE_SHA = "cdb31ba8f3da5e97c0392bc9a99d9c638f3c61cd6fa37dbd699625cf29f8d2cc"
CURRENT = Path(__file__).resolve().parents[1] / "dist" / "ResearchFlow_0.3.0_x64-setup.exe"
EXECUTABLES = ("researchflow.exe", "researchflow-service.exe")


def digest(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def download(folder: Path) -> Path:
    installer = folder / "baseline.exe"
    for attempt in range(3):
        try:
            with urlopen(BASE_URL, timeout=120) as response, installer.open("wb") as stream:
                shutil.copyfileobj(response, stream)
            break
        except (URLError, TimeoutError, ConnectionError):
            if attempt == 2:
                raise
            time.sleep(5)
    if digest(installer) != BASE_SHA:
        raise RuntimeError("The downloaded v0.2.0 installer failed the pinned SHA-256 check")
    return installer


def records(port: int, secret: str, version: str, seed: bool) -> dict:
    http_checks(port, secret)
    headers = {"X-ResearchFlow-Session": secret, "Content-Type": "application/json"}
    opener = build_opener(ProxyHandler({}))

    def query(path, payload=None):
        body = json.dumps(payload).encode() if payload is not None else None
        request = Request(f"http://127.0.0.1:{port}/{path}", body, headers)
        with opener.open(request, timeout=30) as response:
            return json.load(response)

    schema = query("openapi.json")
    if schema["info"]["version"] != version:
        raise RuntimeError(f"Expected the installed API to report {version}")
    if seed:
        project = check_project(port, secret, None)
        fields = schema["components"]["schemas"]["PaperData"]["properties"]
        query(
            "api/papers",
            {
                "title": "Synthetic upgrade study",
                "authors": ["Synthetic A", "Synthetic B"],
                "doi": "10.1234/upgrade.demo",
                "notes": "跨版本合成资料",
                **({"favorite": True} if "favorite" in fields else {}),
                "project_ids": [project["id"]],
            },
        )
    (project,) = query("api/projects")
    (paper,) = query("api/papers")
    detail = query(f"api/papers/{paper['id']}")
    if project["paper_ids"] != [paper["id"]] or detail["project_ids"] != [project["id"]]:
        raise RuntimeError("Project and reference are no longer linked")
    return {
        "project": [project[key] for key in ("id", "name", "description", "paper_ids")],
        "reference": [detail[key] for key in ("id", "title", "authors", "doi", "notes")],
        "favorite": bool(detail.get("favorite", False)),
    }


def inspect_version(target: Path, db: Path, version: str, seed: bool) -> dict:
    env = {**os.environ, "RESEARCHFLOW_DB": str(db)}
    with subprocess.Popen(
        [str(target / "researchflow-service.exe"), "--desktop"],
        env=env,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as process:
        try:
            port, secret = read_ready(process)
            snapshot = records(port, secret, version, seed)
        finally:
            process.stdin.close()
            try:
                code = process.wait(timeout=30)
            except TimeoutError:
                process.kill()
                raise
    if code or not db.is_file():
        raise RuntimeError("Installed service failed or the test database is missing")
    verify_shell(target)
    return snapshot


def install(installer: Path, target: Path, upgrade: bool = False) -> None:
    flags = ["/S", "/UPDATE"] if upgrade else ["/S"]
    command = subprocess.list2cmdline([str(installer), *flags]) + f" /D={target}"
    subprocess.run(command, check=True, timeout=420)


def uninstall(target: Path) -> None:
    command = subprocess.list2cmdline([str(target / "uninstall.exe"), "/S"]) + f" _?={target}"
    subprocess.run(command, check=True, timeout=240)
    if any((target / name).exists() for name in EXECUTABLES):
        raise RuntimeError("Executables remained after uninstalling the upgraded application")


def verify(folder: Path) -> None:
    target = folder / "ResearchFlow"
    db = folder / "test-profile" / "ResearchFlow" / "researchflow.sqlite3"
    if digest(CURRENT) != CURRENT.with_suffix(".exe.sha256").read_text("ascii").split()[0]:
        raise RuntimeError("The v0.3.0 release installer failed its checksum")
    old = download(folder)
    try:
        install(old, target)
        before = inspect_version(target, db, "0.2.0", True)
        hashes = {name: digest(target / name) for name in EXECUTABLES}
        print("Pinned v0.2.0 installed and synthetic reference saved.", flush=True)
        install(CURRENT, target, upgrade=True)
        if not db.is_file() or any(digest(target / name) == hashes[name] for name in EXECUTABLES):
            raise RuntimeError("Upgrade lost the database or left an old executable")
        after = inspect_version(target, db, "0.3.0", False)
        if after != before:
            raise RuntimeError("Project or reference changed during the upgrade")
    finally:
        if (target / "uninstall.exe").is_file():
            uninstall(target)
        else:
            raise RuntimeError("No uninstaller found in the isolated test installation")
    if not db.is_file():
        raise RuntimeError("Uninstall removed the synthetic database")
    print("Windows v0.2.0 to v0.3.0 upgrade, data preservation and uninstallation passed.")


def main() -> None:
    if (
        sys.platform != "win32"
        or os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("RF_RUNNER_ENVIRONMENT") != "github-hosted"
        or os.getenv("RUNNER_OS") != "Windows"
    ):
        raise SystemExit("Only run on a clean GitHub-hosted Windows runner")
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"], prefix="rf-upgrade-") as tmp:
        verify(Path(tmp))


if __name__ == "__main__":
    main()
