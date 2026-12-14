"""Exercise a normal installed Tauri window only on a hosted Windows test runner."""

import hashlib
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
UIA = Path(__file__).resolve().with_name("windows_webview.ps1")
FIXTURES = ("Augment", "Baseline")
Snapshot = list[tuple[int, str, str, str]]


def runner_temp() -> Path | None:
    if os.getenv("RF_VERIFY_INSTALLED_WEBVIEW") != "1":
        return None
    temp = Path(os.getenv("RUNNER_TEMP", ""))
    if (
        sys.platform != "win32"
        or os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("RF_RUNNER_ENVIRONMENT") != "github-hosted"
        or os.getenv("RUNNER_OS") != "Windows"
        or not temp.is_absolute()
        or not temp.is_dir()
    ):
        raise RuntimeError("Native window tests require a GitHub-hosted Windows runner")
    return temp.resolve(strict=True)


def database_path(target: Path, runner: Path, seed: bool) -> Path:
    install = target.parent
    if (
        install.parent != runner
        or not install.name.startswith("rf-install-")
        or target.name != "ResearchFlow"
        or target.resolve(strict=True) != target
    ):
        raise RuntimeError("Unexpected native test installation folder")
    for name in ("researchflow.exe", "researchflow-service.exe"):
        executable = target / name
        if executable.resolve(strict=True) != executable or not executable.is_file():
            raise RuntimeError("Installation executable is missing or redirected")
    folder = install / "window-test"
    if seed:
        folder.mkdir()
    database = folder / "synthetic.sqlite3"
    if (
        folder.resolve(strict=True) != folder
        or database.resolve() != database
        or database.exists() == seed
        or (not seed and not database.is_file())
    ):
        raise RuntimeError("Expected a dedicated, unredirected UI test database")
    return database


def isolated_env(profile: Path, database: Path) -> dict[str, str]:
    windows = Path(os.environ["SystemRoot"])
    path = str(windows / "System32")
    for name in ("python.exe", "uv.exe", "node.exe", "npm.cmd", "rustc.exe", "cargo.exe"):
        if shutil.which(name, path=path):
            raise RuntimeError(f"Development tool {name} present on isolated PATH")
    profile.mkdir()
    for name in ("tmp", "local", "roaming", "webview"):
        (profile / name).mkdir()
    keep = {
        "OS",
        "SYSTEMROOT",
        "WINDIR",
        "SYSTEMDRIVE",
        "COMSPEC",
        "PROGRAMDATA",
        "PROGRAMFILES",
        "PROGRAMFILES(X86)",
        "PROGRAMW6432",
        "COMMONPROGRAMFILES",
        "COMMONPROGRAMFILES(X86)",
        "NUMBER_OF_PROCESSORS",
        "PROCESSOR_ARCHITECTURE",
        "PATHEXT",
        "USERNAME",
        "USERDOMAIN",
    }
    return {
        **{k: v for k, v in os.environ.items() if k.upper() in keep},
        "PATH": path,
        "USERPROFILE": str(profile),
        "LOCALAPPDATA": str(profile / "local"),
        "APPDATA": str(profile / "roaming"),
        "TEMP": str(profile / "tmp"),
        "TMP": str(profile / "tmp"),
        "WEBVIEW2_USER_DATA_FOLDER": str(profile / "webview"),
        "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS": "--force-renderer-accessibility",
        "RESEARCHFLOW_DB": str(database),
    }


def read_back(database: Path) -> Snapshot:
    if database.resolve(strict=True) != database:
        raise RuntimeError("The window test database path changed")
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        rows = db.execute(
            """SELECT r.id,r.name,r.sha256,r.created_at,r.content,o.line,o.raw_row
               FROM runs r LEFT JOIN observations o ON o.run_id=r.id AND o.epoch=74
               ORDER BY r.name"""
        ).fetchall()
    if tuple(row[1] for row in rows) != FIXTURES:
        raise RuntimeError("Expected two and only two synthetic runs from the installed UI")
    for _, name, digest, _, content, line, raw in rows:
        expected = (ROOT / "examples" / name.lower() / "results.csv").read_bytes()
        if content != expected or digest != hashlib.sha256(expected).hexdigest():
            raise RuntimeError("The installed UI did not keep the original CSV bytes and hash")
        if line != 75 or raw != expected.decode().splitlines()[74]:
            raise RuntimeError("The saved observation no longer matches the source row")
    return [row[:4] for row in rows]


def exercise(target: Path, database: Path, phase: str) -> None:
    executable = target / "researchflow.exe"
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    profile = database.parent / phase
    env = isolated_env(profile, database)
    print(f"Native WebView2 {phase}: installed executable, system-only PATH.", flush=True)
    with subprocess.Popen([str(executable)], cwd=profile, env=env) as process:
        try:
            subprocess.run(
                [
                    str(shell),
                    "-NoProfile",
                    "-NonInteractive",
                    "-MTA",
                    "-File",
                    str(UIA),
                    "-ApplicationId",
                    str(process.pid),
                    "-Executable",
                    str(executable),
                    "-Phase",
                    phase,
                ],
                cwd=profile,
                check=True,
                timeout=190,
            )
            if process.wait(timeout=40):
                raise RuntimeError("The normal desktop session did not exit cleanly")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=15)


def verify_window(target: Path, previous: Snapshot | None = None) -> Snapshot | None:
    runner = runner_temp()
    if runner is None:
        return None
    database = database_path(target, runner, previous is None)
    phase = "Seed" if previous is None else "Reopen"
    exercise(target, database, phase)
    current = read_back(database)
    if previous is not None and current != previous:
        raise RuntimeError("Reopening the installed UI changed run IDs, hashes or creation times")
    print(f"Native WebView2 {phase} verified synthetic CSVs and persisted identities.", flush=True)
    return current
