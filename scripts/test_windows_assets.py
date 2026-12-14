"""Synthetic loopback coverage of installed browser resources, without running an installer."""

import tempfile
import unittest
from functools import partial
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from threading import Thread
from unittest.mock import patch

import verify_upgrade_windows as upgrade
import verify_windows as windows
from verify_assets_windows import OCR, bundled_paths, verify_assets

INDEX = b"""<div id="app"></div><script type="module" src="/assets/index-abc.js"></script>
<link rel="stylesheet" href="/assets/index-cde.css">"""
JS = "text/javascript; charset=utf-8"
WORKER = "assets/pdf.worker.min-xyz.mjs"
WASM = "vendor/pdf/wasm/synthetic.wasm"


class AssetChecks(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="rf-synthetic-assets-")
        self.addCleanup(folder.cleanup)
        self.web = Path(folder.name)
        (self.web / "index.html").write_bytes(INDEX)
        mime = {
            "assets/index-abc.js": JS,
            "assets/index-cde.css": "text/css; charset=UTF-8",
            "assets/ReaderPage-def.js": JS,
            WORKER: JS,
            WASM: "application/wasm",
            **dict.fromkeys(OCR, JS),
        }
        self.files = {}
        self.requests = []
        for path, media in mime.items():
            file = self.web / path
            file.parent.mkdir(parents=True, exist_ok=True)
            data = ("synthetic " + path).encode()
            file.write_bytes(data)
            self.files[path] = (200, media, data)
        self.serve()
        self.enterContext(patch("verify_assets_windows.print", create=True))

    def serve(self):
        files, requests = self.files, self.requests

        class Handler(BaseHTTPRequestHandler):
            def do_GET(self):
                path = self.path.removeprefix("/")
                session = self.headers.get("X-ResearchFlow-Session")
                if not path:
                    status, mime, data = 200, "text/html", INDEX
                elif path == "api/runs":
                    status, mime, data = (
                        200 if session == "synthetic" else 403,
                        "application/json",
                        b"[]",
                    )
                else:
                    requests.append((path, session))
                    status, mime, data = files.get(path, (404, "text/plain", b"missing"))
                self.send_response(status)
                self.send_header("Content-Type", mime)
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, *args):
                pass

        host = self.enterContext(HTTPServer(("127.0.0.1", 0), Handler))
        self.port = host.server_port
        thread = Thread(target=host.serve_forever, args=(0.02,), daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(host.shutdown)

    def test_current_service_checks_assets_without_session_old_service_skips_them(self):
        with patch.object(windows, "verify_assets", partial(verify_assets, web=self.web)):
            windows.http_checks(self.port, "synthetic", current=False)
            self.assertEqual(self.requests, [])
            windows.http_checks(self.port, "synthetic")
        self.assertEqual(self.requests, [(name, None) for name in sorted(self.files)])

    def test_upgrade_enables_checks_only_after_installing_the_current_build(self):
        for seed in (True, False):
            with patch.object(upgrade, "http_checks", side_effect=StopIteration) as check:
                with self.assertRaises(StopIteration):
                    upgrade.records(self.port, "synthetic", "1.2.3", seed, ())
                check.assert_called_once_with(self.port, "synthetic", (), current=not seed)

    def test_module_status_mime_contents_and_encoding(self):
        for response, reason in (
            ((404, JS, b""), "HTTP 404"),
            ((302, JS, b""), "HTTP 302"),
            ((200, "application/octet-stream", b"wrong"), "needs text/javascript"),
            ((200, "text/javascript; charset=latin1", b"wrong"), "UTF-8"),
            ((200, JS, b""), "empty"),
            ((200, JS, b"stale bundle"), "differs"),
        ):
            with self.subTest(reason=reason), self.assertRaisesRegex(RuntimeError, reason):
                self.files[WORKER] = response
                verify_assets(self.port, INDEX, self.web)

    def test_a_preload_link_cannot_replace_an_entry_script(self):
        preload = b'<link rel="modulepreload" href="/assets/fragment.js">'
        index = INDEX.replace(
            b'<script type="module" src="/assets/index-abc.js"></script>', preload
        )
        (self.web / "index.html").write_bytes(index)
        with self.assertRaisesRegex(RuntimeError, "module or stylesheet"):
            bundled_paths(self.web, index)

    def test_missing_build_or_installed_resources(self):
        with self.assertRaisesRegex(RuntimeError, "does not match"):
            bundled_paths(self.web, INDEX + b"stale")
        for path in (*OCR, WASM, "assets/index-cde.css"):
            with self.subTest(path=path), self.assertRaisesRegex(RuntimeError, path):
                original = self.files.pop(path)
                try:
                    verify_assets(self.port, INDEX, self.web)
                finally:
                    self.files[path] = original
        (self.web / WORKER).unlink()
        with self.assertRaisesRegex(RuntimeError, "pdf.worker"):
            bundled_paths(self.web, INDEX)
