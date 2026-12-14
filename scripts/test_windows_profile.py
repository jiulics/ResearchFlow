"""Exercise the Windows harness with synthetic files only, without starting an installer."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from verify_upgrade_windows import inspect_version
from verify_webview_windows import window_user
from verify_windows import verify_shell
from windows_test_profile import ROOT, InstalledUser, install_directory


class ProfileTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="rf-host-")
        self.addCleanup(temporary.cleanup)
        self.runner = Path(temporary.name).resolve()
        self.folder = self.runner / "rf-install-测试 安装"
        self.folder.mkdir()
        self.target = install_directory(self.folder)
        self.target.mkdir()
        for name in ("researchflow.exe", "researchflow-service.exe"):
            (self.target / name).write_bytes(b"synthetic fixture, not executable")
        self.windows = self.runner / "Windows"
        self.system = self.windows / "System32"
        self.system.mkdir(parents=True)
        self.user = InstalledUser(self.folder / "本地 用户")
        self.host = {"SystemRoot": str(self.windows), "Path": "synthetic-tools"}

    def test_default_database_persists_but_launch_context_is_fresh(self):
        excluded = (
            "PYTHONHOME",
            "PYTHONPATH",
            "VIRTUAL_ENV",
            "UV_PYTHON",
            "GIT_DIR",
            "GITHUB_WORKSPACE",
            "NODE_PATH",
            "NODE_OPTIONS",
            "RUSTUP_HOME",
            "CARGO_HOME",
            "RESEARCHFLOW_DB",
            "RESEARCHFLOW_WEB_DIR",
            "WEBVIEW2_BROWSER_EXECUTABLE_FOLDER",
            "WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS",
            "PIP_CONFIG_FILE",
            "PATHEXT",
        )
        self.host.update(dict.fromkeys(excluded, "synthetic-inherited-value"))
        first = self.user.launch(source=self.host)
        env = first["env"]
        self.assertFalse(any(value == "synthetic-inherited-value" for value in env.values()))
        self.assertEqual(env["PATH"], str(self.system))
        self.assertNotIn("RESEARCHFLOW_DB", env)
        self.assertNotIn("RESEARCHFLOW_WEB_DIR", env)
        self.assertIn(" ", str(first["cwd"]))
        self.assertFalse(str(first["cwd"]).isascii())
        self.assertEqual(list(first["cwd"].iterdir()), [])
        for field in (
            "APPDATA",
            "LOCALAPPDATA",
            "USERPROFILE",
            "HOME",
            "TEMP",
            "TMP",
            "WEBVIEW2_USER_DATA_FOLDER",
        ):
            self.assertTrue(Path(env[field]).resolve().is_relative_to(self.user.home))
        expected = Path(env["LOCALAPPDATA"]) / "ResearchFlow" / "researchflow.sqlite3"
        self.assertEqual(self.user.database, expected)
        expected.parent.mkdir()
        expected.write_bytes(b"synthetic")
        second = self.user.launch(source=self.host, accessibility=True)
        self.assertEqual(expected.read_bytes(), b"synthetic")
        self.assertNotEqual(first["cwd"], second["cwd"])
        for field in ("TEMP", "WEBVIEW2_USER_DATA_FOLDER"):
            self.assertNotEqual(env[field], second["env"][field])
        self.assertEqual(
            second["env"]["WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS"], "--force-renderer-accessibility"
        )

    def test_developer_commands_in_the_search_path_reject_the_fixture(self):
        for name in ("python.exe", "git.exe", "uv.exe", "node.exe", "npm.cmd", "cargo.exe"):
            with self.subTest(name=name):
                tool = self.system / name
                tool.touch()
                with self.assertRaisesRegex(RuntimeError, "Development tool"):
                    self.user.launch(source=self.host)
                tool.unlink()

    def test_no_source_checkout_or_plain_ascii_installation(self):
        with self.assertRaisesRegex(RuntimeError, "outside"):
            InstalledUser(ROOT).launch(source=self.host)
        with self.assertRaisesRegex(RuntimeError, "Unicode"):
            install_directory(self.runner)

    def test_repair_reopens_a_real_existing_default_path(self):
        user = window_user(self.target, self.runner, True, None)
        with self.assertRaises(RuntimeError):
            window_user(self.target, self.runner, False, None)
        user.database.parent.mkdir(parents=True)
        user.database.touch()
        self.assertEqual(window_user(self.target, self.runner, False, None), user)
        with self.assertRaises(RuntimeError):
            window_user(self.target, self.runner, True, None)

    def test_upgrade_requires_the_original_database_under_the_test_installation(self):
        folder = self.runner / "rf-upgrade-合成 空格"
        folder.mkdir()
        target = install_directory(folder)
        target.mkdir()
        for name in ("researchflow.exe", "researchflow-service.exe"):
            (target / name).touch()
        migrated = InstalledUser(folder / "跨版 用户")
        with self.assertRaises(RuntimeError):
            window_user(target, self.runner, True, migrated)
        migrated.database.parent.mkdir(parents=True)
        migrated.database.write_bytes(b"synthetic")
        self.assertEqual(window_user(target, self.runner, True, migrated), migrated)
        with self.assertRaises(RuntimeError):
            window_user(target, self.runner, True, self.user)

    def test_upgrade_service_uses_an_isolated_process_and_checks_reopened_runs(self):
        self.user.database.parent.mkdir(parents=True)
        self.user.database.touch()
        runs = ("Augment", "Baseline")
        with (
            patch("windows_test_profile.os.environ", self.host),
            patch("verify_upgrade_windows.subprocess.Popen") as launch,
            patch("verify_upgrade_windows.read_ready", return_value=(19000, "synthetic")),
            patch("verify_upgrade_windows.records", return_value={"id": 1}) as records,
            patch("verify_upgrade_windows.verify_shell") as smoke,
        ):
            process = launch.return_value.__enter__.return_value
            process.wait.return_value = 0
            result = inspect_version(self.target, self.user, "0.3.0", False, runs)
        self.assertEqual(result, {"id": 1})
        self.assertEqual(
            launch.call_args.args[0], [str(self.target / "researchflow-service.exe"), "--desktop"]
        )
        self.assertEqual(launch.call_args.kwargs["env"]["PATH"], str(self.system))
        self.assertTrue(launch.call_args.kwargs["cwd"].is_relative_to(self.user.home))
        self.assertNotIn("RESEARCHFLOW_DB", launch.call_args.kwargs["env"])
        records.assert_called_once_with(19000, "synthetic", "0.3.0", False, runs)
        process.stdin.close.assert_called_once()
        smoke.assert_not_called()

    def test_smoke_uses_the_installed_app_and_the_profile(self):
        with (
            patch("windows_test_profile.os.environ", self.host),
            patch("verify_windows.subprocess.run") as run,
        ):
            verify_shell(self.target, self.user)
        self.assertEqual(
            run.call_args.args[0], [str(self.target / "researchflow.exe"), "--smoke-test"]
        )
        self.assertEqual(run.call_args.kwargs["env"]["PATH"], str(self.system))
        self.assertTrue(run.call_args.kwargs["cwd"].is_relative_to(self.user.home))


if __name__ == "__main__":
    unittest.main()
