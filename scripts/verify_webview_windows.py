"""Exercise a normal installed Tauri window only on a hosted Windows test runner."""

import hashlib
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

from windows_test_profile import InstalledUser, install_directory

ROOT = Path(__file__).resolve().parents[1]
UIA = Path(__file__).resolve().with_name("windows_webview.ps1")
FIXTURES = ("Augment", "Baseline")
EXAMPLE_TABLES = (
    "projects",
    "plans",
    "papers",
    "paper_versions",
    "translations",
    "reading_positions",
    "documents",
    "figures",
    "saved_plots",
    "analyses",
)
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


def window_user(
    target: Path, runner: Path, seed: bool, migrated: InstalledUser | None
) -> InstalledUser:
    install = target.parent
    prefix = "rf-upgrade-" if migrated else "rf-install-"
    if (
        install.parent != runner
        or not install.name.startswith(prefix)
        or target != install_directory(install)
        or target.resolve(strict=True) != target
    ):
        raise RuntimeError("Unexpected native test installation folder")
    for name in ("researchflow.exe", "researchflow-service.exe"):
        executable = target / name
        if executable.resolve(strict=True) != executable or not executable.is_file():
            raise RuntimeError("Installation executable is missing or redirected")
    user = migrated or InstalledUser(install / "窗口 用户")
    existing = migrated is not None or not seed
    if (
        user.home.parent != install
        or user.database.resolve() != user.database
        or user.database.exists() != existing
        or (existing and not user.database.is_file())
    ):
        raise RuntimeError("Expected the dedicated, unredirected UI test database")
    return user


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


def personal_state(database: Path) -> tuple[list[tuple], ...]:
    """The freshly seeded UI profile can contain only the two synthetic experiments."""
    with closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as db:
        for table in EXAMPLE_TABLES:
            if db.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone():
                raise RuntimeError(f"Unexpected example content in the personal {table} table")
        return (
            db.execute("SELECT * FROM runs ORDER BY id").fetchall(),
            db.execute("SELECT * FROM observations ORDER BY run_id, epoch").fetchall(),
            db.execute("SELECT * FROM run_meta ORDER BY run_id").fetchall(),
        )


def exercise(target: Path, user: InstalledUser, phase: str) -> None:
    executable = target / "researchflow.exe"
    shell = Path(os.environ["SystemRoot"]) / "System32/WindowsPowerShell/v1.0/powershell.exe"
    context = user.launch(accessibility=True)
    print(f"Native WebView2 {phase}: installed executable, system-only PATH.", flush=True)
    failure = ""
    with subprocess.Popen([str(executable)], **context) as process:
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
                    "-WebViewFolder",
                    context["env"]["WEBVIEW2_USER_DATA_FOLDER"],
                    "-Phase",
                    phase,
                ],
                cwd=target.parent,
                check=True,
                timeout=300 if phase == "Example" else 230,
            )
        except subprocess.CalledProcessError as error:
            failure = f"Native WebView2 {phase} failed (driver exit {error.returncode})"
        except (subprocess.TimeoutExpired, OSError) as error:
            failure = f"Native WebView2 {phase} driver failed ({type(error).__name__})"

        # Do not kill the shell while it is still waiting for its sidecar to finish.
        try:
            code = process.wait(timeout=40)
        except subprocess.TimeoutExpired:
            process.terminate()
            process.wait(timeout=15)
            problem = failure or f"Native WebView2 {phase} failed"
            raise RuntimeError(f"{problem}, desktop did not exit after the grace period") from None
        if failure:
            raise RuntimeError(failure)
        if code:
            raise RuntimeError("The normal desktop session did not exit cleanly")
    if phase == "Example" and any(Path(context["env"]["TEMP"]).glob("researchflow-example-*")):
        raise RuntimeError("The closed WebView left a temporary example workspace on disk")


def verify_window(
    target: Path, previous: Snapshot | None = None, *, migrated: InstalledUser | None = None
) -> Snapshot | None:
    runner = runner_temp()
    if runner is None:
        return None
    user = window_user(target, runner, previous is None, migrated)
    phase = "Seed" if previous is None else "Reopen"
    exercise(target, user, phase)
    current = read_back(user.database)
    if previous is None and migrated is None:
        before = personal_state(user.database)
        exercise(target, user, "Example")
        if read_back(user.database) != current or personal_state(user.database) != before:
            raise RuntimeError("The example tour modified personal experiment data")
        print("Installed example preview and personal workspace isolation verified.", flush=True)
    if previous is not None and current != previous:
        raise RuntimeError("Reopening the installed UI changed run IDs, hashes or creation times")
    print(f"Native WebView2 {phase} verified synthetic CSVs and persisted identities.", flush=True)
    return current
