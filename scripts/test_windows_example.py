"""Isolated sample checks. No installer, network, application process or real profile."""

import hashlib
import sqlite3
import subprocess
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock, call, patch

import verify_webview_windows as windows
from windows_test_profile import InstalledUser


def seed(database: Path) -> None:
    database.parent.mkdir(parents=True)
    with closing(sqlite3.connect(database)) as db, db:
        for table in windows.EXAMPLE_TABLES:
            db.execute(f"CREATE TABLE {table}(id INTEGER)")
        db.execute("CREATE TABLE runs(id, name, sha256, created_at, content)")
        db.execute("CREATE TABLE observations(run_id, epoch, line, raw_row)")
        db.execute("CREATE TABLE run_meta(run_id, metadata)")
        for key, name in enumerate(windows.FIXTURES, 1):
            db.execute("INSERT INTO run_meta VALUES(?, 'original')", (key,))
            data = (windows.ROOT / "examples" / name.lower() / "results.csv").read_bytes()
            db.execute(
                "INSERT INTO runs VALUES (?, ?, ?, ?, ?)",
                (key, name, hashlib.sha256(data).hexdigest(), f"synthetic-{key}", data),
            )
            db.execute(
                "INSERT INTO observations VALUES (?, 74, 75, ?)",
                (key, data.decode().splitlines()[74]),
            )


class InstalledExampleTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="rf-simulated-")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.target = self.root / "fixture"
        self.user = InstalledUser(self.root / "合成 窗口")
        seed(self.user.database)
        self.enterContext(patch.object(windows, "print", create=True))
        self.enterContext(patch.object(windows, "runner_temp", return_value=self.root))
        self.enterContext(patch.object(windows, "window_user", return_value=self.user))
        self.driver = windows.exercise
        self.exercise = self.enterContext(patch.object(windows, "exercise"))

    def test_new_install_runs_tour_once_then_reopens_only_the_personal_workspace(self):
        snapshot = windows.verify_window(self.target)
        self.assertEqual(len(snapshot), 2)
        self.assertEqual(snapshot, windows.verify_window(self.target, snapshot))
        self.assertEqual(
            self.exercise.call_args_list,
            [call(self.target, self.user, phase) for phase in ("Seed", "Example", "Reopen")],
        )

    def test_upgrades_preserve_preexisting_projects_and_skip_the_extra_tour(self):
        with closing(sqlite3.connect(self.user.database)) as db, db:
            db.execute("INSERT INTO projects VALUES(1)")
        windows.verify_window(self.target, migrated=self.user)
        self.exercise.assert_called_once_with(self.target, self.user, "Seed")

    def test_leaked_example_content_or_changed_identity_prevents_success(self):
        def contaminate(target, user, phase):
            if phase == "Example":
                with closing(sqlite3.connect(user.database)) as db, db:
                    db.execute(query)

        self.exercise.side_effect = contaminate
        for table in windows.EXAMPLE_TABLES:
            with self.subTest(table=table):
                query = f"INSERT INTO {table} VALUES(1)"
                with self.assertRaisesRegex(RuntimeError, table):
                    windows.verify_window(self.target)
                with closing(sqlite3.connect(self.user.database)) as db, db:
                    db.execute(f"DELETE FROM {table}")
        for query in (
            "UPDATE runs SET created_at='different'",
            "UPDATE run_meta SET metadata='bad'",
        ):
            with self.subTest(query=query), self.assertRaisesRegex(RuntimeError, "modified"):
                windows.verify_window(self.target)

    def test_driver_failures_cannot_be_reported_as_verified(self):
        self.exercise.side_effect = [None, RuntimeError("missing report preview")]
        with self.assertRaisesRegex(RuntimeError, "missing report preview"):
            windows.verify_window(self.target)

    def test_leftover_sample_folder_fails_after_a_mock_graceful_close(self):
        (self.root / "researchflow-example-synthetic").mkdir()
        user = Mock()
        user.launch.return_value = {
            "cwd": self.root,
            "env": {"TEMP": str(self.root), "WEBVIEW2_USER_DATA_FOLDER": str(self.root / "web")},
        }
        with (
            patch.dict(windows.os.environ, {"SystemRoot": str(self.root)}),
            patch.object(windows.subprocess, "Popen") as launch,
            patch.object(windows.subprocess, "run") as invoke,
        ):
            process = launch.return_value.__enter__.return_value
            process.pid = 321
            process.poll.return_value = process.wait.return_value = 0
            with self.assertRaisesRegex(RuntimeError, "temporary example"):
                self.driver(self.target, user, "Example")
            self.assertEqual(invoke.call_args.args[0][-2:], ["-Phase", "Example"])
            process.terminate.assert_not_called()

    def test_failed_driver_waits_for_normal_exit_without_echoing_its_command(self):
        user = Mock()
        user.launch.return_value = {
            "cwd": self.root,
            "env": {"TEMP": str(self.root), "WEBVIEW2_USER_DATA_FOLDER": "synthetic-customer"},
        }
        with (
            patch.dict(windows.os.environ, {"SystemRoot": str(self.root)}),
            patch.object(windows.subprocess, "Popen") as launch,
            patch.object(windows.subprocess, "run") as invoke,
        ):
            process = launch.return_value.__enter__.return_value
            process.pid = 321
            process.wait.return_value = 0
            process.poll.return_value = None
            invoke.side_effect = subprocess.CalledProcessError(1, ["synthetic-customer"])
            with self.assertRaisesRegex(RuntimeError, "driver exit 1") as result:
                self.driver(self.target, user, "Example")
            self.assertNotIn("synthetic-customer", str(result.exception))
            process.wait.assert_called_once_with(timeout=40)
            process.terminate.assert_not_called()
            process.wait.side_effect = [subprocess.TimeoutExpired("test", 40), 1]
            with self.assertRaisesRegex(RuntimeError, "driver exit 1.*grace period"):
                self.driver(self.target, user, "Example")
            process.terminate.assert_called_once()

    def test_only_the_hosted_path_invokes_automation(self):
        with patch.object(windows, "runner_temp", return_value=None):
            self.assertIsNone(windows.verify_window(self.target))
        self.exercise.assert_not_called()


if __name__ == "__main__":
    unittest.main()
