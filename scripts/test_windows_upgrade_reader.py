"""Exercise stored page checks using synthetic HTTP responses and no desktop installation."""

import json
import unittest
from hashlib import sha256
from io import BytesIO
from unittest.mock import patch

import verify_upgrade_windows as upgrade
import windows_upgrade_reader as reader


class UpgradeReaderTests(unittest.TestCase):
    def setUp(self):
        self.path = "api/reading/24/9/pages/1"
        self.pdf = reader.blank_pdf()
        self.paper = {"id": 24, "version_id": None, "sha256": ""}
        self.page = {"body": "", "ocr": 0, "revision": "a" * 64}
        self.writes = []

    def request(self, path, data=None, *, method=None, mime="application/json"):
        if data is not None:
            self.writes.append(path)
        if path == "api/papers/24/versions":
            self.assertIn("multipart/form-data", mime)
            self.assertIn(b'name="file"', data)
            self.assertIn(self.pdf, data)
            self.paper.update(version_id=9, sha256=sha256(self.pdf).hexdigest())
            result = self.paper
        elif path == "api/papers/24":
            result = self.paper
        elif path == "api/papers/24/pdf?version_id=9":
            return self.pdf
        elif path == self.path + "?editing=true":
            result = self.page
        elif path == self.path:
            self.assertEqual(method, "PUT")
            self.assertEqual(data["expected_revision"], self.page["revision"])
            self.page = {"body": data["body"], "ocr": 1, "revision": "b" * 64}
            result = self.page
        else:
            self.fail(f"Unexpected upgrade request to {path}")
        return json.dumps(result).encode()

    def test_older_baselines_do_not_need_the_page_edit_api(self):
        for version in ("0.2.0", "0.3.0"):
            self.assertIsNone(reader.cache(self.request, self.paper, version, seed=True))
        self.assertIsNone(reader.cache(self.request, self.paper, "0.5.0", seed=False))
        self.assertFalse(self.writes)

    def test_upgrade_records_recheck_the_reader_over_the_same_session(self):
        self.paper.update(title="Synthetic", authors=[], notes="", doi="", project_ids=[5])
        project = {"id": 5, "name": "Study", "description": "", "paper_ids": [24]}
        schema = {"components": {"schemas": {"PaperData": {"properties": {}}}}}
        resources = {"openapi.json": schema, "api/projects": [project], "api/papers": [self.paper]}

        def respond(request, timeout):
            self.assertEqual(request.host, "127.0.0.1:18999")
            self.assertEqual(request.get_header("X-researchflow-session"), "session")
            path = request.selector.removeprefix("/")
            if path in resources:
                return BytesIO(json.dumps(resources[path]).encode())
            mime = request.get_header("Content-type")
            data = request.data
            if data and mime == "application/json":
                data = json.loads(data)
            return BytesIO(self.request(path, data, method=request.get_method(), mime=mime))

        with (
            patch.object(upgrade, "http_checks"),
            patch.object(upgrade, "check_project", return_value=project),
            patch.object(upgrade, "build_opener") as opener,
        ):
            opener.return_value.open.side_effect = respond
            schema["info"] = {"version": "0.4.0"}
            before = upgrade.records(18999, "session", "0.4.0", True, ())
            self.assertEqual(before["reader"]["revision"], self.page["revision"])
            schema["info"] = {"version": "0.5.0"}
            self.assertEqual(upgrade.records(18999, "session", "0.5.0", False, ()), before)
            self.paper["version_id"] = None
            self.assertNotEqual(upgrade.records(18999, "session", "0.5.0", False, ()), before)
        self.assertEqual(self.writes, ["api/papers/24/versions", self.path])

    def test_reads_the_same_page_without_reseeding_after_upgrade_or_window_close(self):
        snapshot = reader.cache(self.request, self.paper.copy(), "0.4.0", seed=True)
        self.assertTrue(snapshot)
        self.assertEqual(self.writes, ["api/papers/24/versions", self.path])
        self.writes.clear()
        for _ in range(2):
            self.assertEqual(reader.cache(self.request, self.paper, "0.5.0", seed=False), snapshot)
        self.assertFalse(self.writes)
        self.page["revision"] = "c" * 64
        self.assertNotEqual(reader.cache(self.request, self.paper, "0.5.0", seed=False), snapshot)

    def test_damaged_pdf_or_lost_correction_is_detected_without_repair(self):
        reader.cache(self.request, self.paper, "0.4.0", seed=True)
        self.writes.clear()
        original = self.page.copy()
        for update in ({"ocr": 0}, {"body": "changed"}, {"revision": ""}):
            with self.subTest(update=update):
                self.page = {**original, **update}
                with self.assertRaisesRegex(RuntimeError, "OCR"):
                    reader.cache(self.request, self.paper, "0.5.0", seed=False)
        self.page = original
        self.pdf += b"changed"
        with self.assertRaisesRegex(RuntimeError, "PDF"):
            reader.cache(self.request, self.paper, "0.5.0", seed=False)
        self.assertFalse(self.writes)
