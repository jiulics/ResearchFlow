"""Verify upgrade ordering and checksums without network access or installer execution."""

import hashlib
import json
import tempfile
import unittest
from io import BytesIO
from pathlib import Path
from unittest.mock import patch

import verify_upgrade_windows as upgrade
from windows_upgrade_packages import (
    BASELINES,
    Baseline,
    Installer,
    current_installer,
    digest,
    filename,
)


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory(prefix="rf-upgrade-版本 测试")
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.version = "9.8.7"
        config = self.root / "apps" / "desktop" / "src-tauri" / "tauri.conf.json"
        config.parent.mkdir(parents=True)
        config.write_text(json.dumps({"version": self.version}), "utf-8")
        self.current = self.root / "dist" / filename(self.version)
        self.current.parent.mkdir()
        self.current.write_bytes(b"synthetic current version")
        self.checksum = self.current.with_suffix(".exe.sha256")
        self.checksum.write_text(f"{digest(self.current)}  {self.current.name}\n", "ascii")

    def test_target_follows_tauri_and_requires_matching_checksum_and_name(self):
        self.assertEqual(current_installer(self.root), Installer(self.version, self.current))
        self.checksum.write_text(f"{digest(self.current)}  wrong.exe", "ascii")
        with self.assertRaisesRegex(RuntimeError, self.version):
            current_installer(self.root)
        self.checksum.write_text(f"{'0' * 64}  {self.current.name}", "ascii")
        with self.assertRaisesRegex(RuntimeError, self.version):
            current_installer(self.root)
        with self.assertRaises(ValueError):
            filename("../9.8.7")

    def test_download_is_versioned_and_an_unverified_payload_never_runs(self):
        self.assertEqual([item.version for item in BASELINES], ["0.2.0", "0.3.0", "0.4.0"])
        self.assertEqual(len({item.sha256 for item in BASELINES}), len(BASELINES))
        for baseline in BASELINES:
            self.assertRegex(baseline.sha256, r"^[0-9a-f]{64}$")
            url = "https://github.com/jiulics/ResearchFlow/releases/download/v" + baseline.version
            self.assertEqual(
                baseline.url, url + "/ResearchFlow_" + baseline.version + "_x64-setup.exe"
            )
            with patch("windows_upgrade_packages.urlopen", return_value=BytesIO(b"bad")):
                with self.assertRaisesRegex(RuntimeError, "SHA-256"):
                    baseline.fetch(self.root)

    def test_each_upgrade_uses_its_own_disposable_installation(self):
        current = current_installer(self.root)
        with (
            patch.object(upgrade, "runner_temp", return_value=self.root),
            patch.object(upgrade, "current_installer", return_value=current),
            patch.object(upgrade, "verify") as verify,
        ):
            upgrade.main()
        calls = [call.args for call in verify.call_args_list]
        self.assertEqual([call[1] for call in calls], list(BASELINES))
        self.assertEqual([call[2] for call in calls], [current] * len(BASELINES))
        self.assertEqual(len({call[0] for call in calls}), len(BASELINES))
        self.assertTrue(all(not folder.exists() for folder, _, _ in calls))

    def test_same_version_or_downgrade_stops_before_any_install(self):
        for version in ("0.3.9", "0.4.0"):
            with (
                self.subTest(version=version),
                patch.object(upgrade, "runner_temp", return_value=self.root),
                patch.object(
                    upgrade, "current_installer", return_value=Installer(version, self.current)
                ),
                patch.object(upgrade, "verify") as verify,
            ):
                with self.assertRaisesRegex(RuntimeError, "newer"):
                    upgrade.main()
                verify.assert_not_called()

    def test_default_profile_is_reopened_after_the_upgraded_window_closes(self):
        content = b"synthetic baseline"
        old = Baseline("0.2.0", hashlib.sha256(content).hexdigest())
        current = current_installer(self.root)
        profiles = []
        versions = []

        def pretend_install(path, target, upgrade=False):
            target.mkdir(exist_ok=upgrade)
            for name in ("researchflow.exe", "researchflow-service.exe", "uninstall.exe"):
                (target / name).write_bytes(path.read_bytes())

        def pretend_read(target, user, version, seed, runs=()):
            profiles.append(user.home)
            versions.append((version, seed, runs))
            if seed:
                user.database.parent.mkdir(parents=True)
                user.database.write_bytes(b"synthetic data")
            self.assertEqual(user.database.read_bytes(), b"synthetic data")
            return {"record": 42}

        with (
            patch("windows_upgrade_packages.urlopen", return_value=BytesIO(content)),
            patch.object(upgrade, "install", side_effect=pretend_install),
            patch.object(upgrade, "inspect_version", side_effect=pretend_read),
            patch.object(upgrade, "verify_window", return_value=[]) as window,
            patch.object(upgrade, "uninstall") as uninstall,
            patch("builtins.print") as output,
        ):
            upgrade.verify(self.root, old, current)
        self.assertIn(f"v{old.version} to v{self.version}", output.call_args.args[0])
        self.assertEqual(
            versions,
            [
                (old.version, True, ()),
                (self.version, False, ()),
                (self.version, False, upgrade.FIXTURES),
            ],
        )
        self.assertEqual(set(profiles), {window.call_args.kwargs["migrated"].home})
        uninstall.assert_called_once()


if __name__ == "__main__":
    unittest.main()
