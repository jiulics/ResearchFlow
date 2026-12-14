import re
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from release_version import ROOT, TARGETS, fields, prepare


class ReleaseVersionTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for filename in TARGETS:
            dest = self.root / filename
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes((ROOT / filename).read_bytes())

    def test_updates_only_application_fields_and_preserves_line_endings(self):
        current, _ = prepare(self.root, None)
        lock = self.root / "apps/api/uv.lock"
        extra = f'\r\n[[package]]\r\nname = "example"\r\nversion = "{current}"\r\n'.encode()
        lock.write_bytes(lock.read_bytes() + extra)
        target = "12.34.56"
        version, pending = prepare(self.root, target)
        self.assertEqual(current, version)
        self.assertEqual(len(TARGETS), len(pending))
        self.assertTrue(pending[lock].endswith(extra))
        for path, data in pending.items():
            path.write_bytes(data)
        self.assertEqual(prepare(self.root, target), (target, {}))

    def test_mismatched_nested_lock_reports_the_file_before_any_edits(self):
        name = "apps/web/package-lock.json"
        path = self.root / name
        data = path.read_text(encoding="utf-8")
        start, end, _ = fields(name, data)[1]
        path.write_text(data[:start] + "101.11.2" + data[end:], encoding="utf-8")
        with self.assertRaisesRegex(ValueError, re.escape(name)):
            prepare(self.root, "101.11.3")

    def test_missing_and_double_fields(self):
        path = "apps/extension/manifest.json"
        for sample in ("", '  "version": "1.2.3"\n' * 2):
            with self.assertRaisesRegex(ValueError, re.escape(path)):
                fields(path, sample)

    def test_rejects_invalid_release_numbers(self):
        for invalid in ("", "v0.5", "0.00.1", "1.2.3-rc1", "１.２.３", "1.2.3.4"):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                prepare(self.root, invalid)
