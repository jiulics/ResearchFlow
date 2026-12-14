"""Upgrade pinned public baselines on a disposable Windows runner."""

import json
import subprocess
import tempfile
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener

from verify_webview_windows import FIXTURES, runner_temp, verify_window
from verify_windows import check_project, http_checks, read_ready, verify_shell
from windows_test_profile import InstalledUser, install_directory
from windows_upgrade_packages import (
    BASELINES,
    Baseline,
    Installer,
    current_installer,
    digest,
    version_key,
)
from windows_upgrade_reader import cache as reader_cache

EXECUTABLES = ("researchflow.exe", "researchflow-service.exe")


def records(port: int, secret: str, version: str, seed: bool, runs: tuple[str, ...]) -> dict:
    http_checks(port, secret, runs, current=not seed)
    opener = build_opener(ProxyHandler({}))

    def fetch(path, data=None, *, method=None, mime="application/json"):
        headers = {"X-ResearchFlow-Session": secret, "Content-Type": mime}
        if data is not None and not isinstance(data, bytes):
            data = json.dumps(data).encode()
        request = Request(f"http://127.0.0.1:{port}/{path}", data, headers, method=method)
        with opener.open(request, timeout=30) as response:
            return response.read()

    def query(path, payload=None):
        return json.loads(fetch(path, payload))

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
        "reader": reader_cache(fetch, detail, version, seed=seed),
    }


def inspect_version(
    target: Path, user: InstalledUser, version: str, seed: bool, runs: tuple[str, ...] = ()
) -> dict:
    with subprocess.Popen(
        [str(target / "researchflow-service.exe"), "--desktop"],
        **user.launch(),
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    ) as process:
        try:
            port, secret = read_ready(process)
            snapshot = records(port, secret, version, seed, runs)
        finally:
            process.stdin.close()
            try:
                code = process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                raise
    if code or not user.database.is_file():
        raise RuntimeError("Installed service failed or the test database is missing")
    if not runs:
        verify_shell(target, user)
    return snapshot


def install(installer: Path, target: Path, upgrade: bool = False) -> None:
    flags = ["/S", "/UPDATE"] if upgrade else ["/S"]
    command = subprocess.list2cmdline([str(installer), *flags]) + f" /D={target}"
    subprocess.run(command, cwd=target.parent, check=True, timeout=420)


def uninstall(target: Path) -> None:
    command = subprocess.list2cmdline([str(target / "uninstall.exe"), "/S"]) + f" _?={target}"
    subprocess.run(command, cwd=target.parent, check=True, timeout=240)
    if any((target / name).exists() for name in EXECUTABLES):
        raise RuntimeError("Executables remained after uninstalling the upgraded application")


def verify(folder: Path, baseline: Baseline, current: Installer) -> None:
    target = install_directory(folder.resolve(strict=True))
    user = InstalledUser(target.parent / "跨版 用户")
    old = baseline.fetch(folder)
    print(f"Testing installed v{old.version} to v{current.version} upgrade.", flush=True)
    try:
        install(old.path, target)
        before = inspect_version(target, user, old.version, True)
        hashes = {name: digest(target / name) for name in EXECUTABLES}
        print(f"Pinned v{old.version} installed and synthetic reference saved.", flush=True)
        install(current.path, target, upgrade=True)
        if not user.database.is_file() or any(
            digest(target / name) == hashes[name] for name in EXECUTABLES
        ):
            raise RuntimeError("Upgrade lost the database or left an old executable")
        after = inspect_version(target, user, current.version, False)
        if after != before:
            raise RuntimeError("Project, reference or reader cache changed during the upgrade")
        if verify_window(target, migrated=user) is None:
            raise RuntimeError("Expected a normal window session in the upgraded profile")
        if inspect_version(target, user, current.version, False, FIXTURES) != before:
            raise RuntimeError("The upgraded window changed the original synthetic library")
    finally:
        if (target / "uninstall.exe").is_file():
            uninstall(target)
        else:
            raise RuntimeError("No uninstaller found in the isolated test installation")
    if not user.database.is_file():
        raise RuntimeError("Uninstall removed the synthetic database")
    print(f"Windows v{old.version} to v{current.version} upgrade, data and uninstall passed.")


def main() -> None:
    runner = runner_temp()
    if runner is None:
        raise SystemExit("Enable installed WebView checks on a GitHub-hosted Windows runner")
    current = current_installer()
    if any(version_key(base.version) >= version_key(current.version) for base in BASELINES):
        raise RuntimeError("The target release must be newer than every upgrade baseline")
    for baseline in BASELINES:
        with tempfile.TemporaryDirectory(dir=runner, prefix="rf-upgrade-研流 ") as tmp:
            verify(Path(tmp), baseline, current)


if __name__ == "__main__":
    main()
