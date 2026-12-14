"""End-to-end native messaging test for disposable GitHub-hosted Windows runners only."""

import argparse
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener
from zipfile import ZIP_DEFLATED, ZipFile

from verify_windows import read_ready

ROOT = Path(__file__).resolve().parents[1]
HOST = "org.researchflow.capture"
SERVICE = ROOT / "apps/desktop/src-tauri/target/release/researchflow-service.exe"
BROWSERS = (r"Google\Chrome", r"Microsoft\Edge")


def check_registration(expected: Path | None) -> None:
    import winreg

    for browser in BROWSERS:
        key = rf"Software\{browser}\NativeMessagingHosts\{HOST}"
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key) as handle:
                if expected is None:
                    raise RuntimeError("Refusing to use an existing native host registration")
                value, _ = winreg.QueryValueEx(handle, "")
                if Path(value) != expected:
                    raise RuntimeError("Unexpected native host manifest")
        except FileNotFoundError:
            if expected is not None:
                raise


def unpack_extension(folder: Path) -> Path:
    source = ROOT / "apps/extension"
    archive = folder / "extension.zip"
    with ZipFile(archive, "w", ZIP_DEFLATED) as output:
        for item in source.iterdir():
            if item.is_file() and item.suffix in {".js", ".css", ".html", ".json"}:
                output.write(item, item.name)
    unpacked = folder / "extension"
    with ZipFile(archive) as package:
        package.extractall(unpacked)
    return unpacked


def check_fields(item: dict, queued: dict, url: str) -> None:
    expected = {
        "title": "Synthetic 合成测试",
        "authors": ["First Synthetic", "Second Synthetic"],
        "journal": "Demo Conference",
        "year": 2024,
        "doi": "10.1234/demo.123",
        "arxiv_id": "2401.00001v2",
        "url": url,
        "abstract": "Synthetic abstract.",
    }
    pdf = "https://journal.example.org/stamp?arnumber=73&format=pdf"
    if queued.get("pdf_url") != pdf or item.get("pdf_urls") != [pdf]:
        raise RuntimeError("Public PDF link was lost or duplicated")
    if item["versions"] or item["notes"]:
        raise RuntimeError("Link capture must not create PDF versions or modify notes")
    for key, value in expected.items():
        if item[key] != value or queued[key] != value:
            raise RuntimeError(f"Queue or database changed field {key}")


def verify_database(env: dict[str, str], url: str) -> None:
    database = Path(env["RESEARCHFLOW_DB"])
    inbox = database.parent / "inbox"
    records = [json.loads(f.read_text("utf-8")) for f in inbox.glob("*.json")]
    if len(records) != 2 or records[0] != records[1]:
        raise RuntimeError("Expected two identical browser deliveries")
    with subprocess.Popen(
        [str(SERVICE), "--desktop"], stdin=subprocess.PIPE, stdout=subprocess.PIPE, env=env
    ) as process:
        try:
            port, secret = read_ready(process)
            headers = {"X-ResearchFlow-Session": secret}
            opener = build_opener(ProxyHandler({}))

            def query(route, body=None):
                request = Request(f"http://127.0.0.1:{port}/api/{route}", body, headers)
                with opener.open(request, timeout=20) as response:
                    return json.load(response)

            if query("papers") != []:
                raise RuntimeError("The disposable database must start empty")
            for count in (1, 0):
                if query("capture/import", b"") != {"count": count, "failed": 0}:
                    raise RuntimeError("Capture import did not deduplicate the two messages")
            (paper,) = query("papers")
            item = query(f"papers/{paper['id']}")
            check_fields(item, records[0], url)
        finally:
            process.stdin.close()
            try:
                code = process.wait(timeout=30)
            except TimeoutError:
                process.kill()
                raise
    if code or not database.is_file() or any(inbox.iterdir()):
        raise RuntimeError("Service failed, database missing or inbox not empty")


def verify(channel: str, folder: Path) -> None:
    extension = unpack_extension(folder)
    db = folder / "data" / "test.sqlite3"
    profile = folder / "appdata"
    profile.mkdir()
    manifest = profile / "ResearchFlow" / f"{HOST}.json"
    env = {**os.environ, "LOCALAPPDATA": str(profile), "RESEARCHFLOW_DB": str(db)}

    def browser(mode: str) -> dict:
        script = ROOT / "tests/browser/extension/capture.js"
        command = ["node", str(script), str(extension), str(folder), channel, mode]
        return json.loads(subprocess.check_output(command, env=env, timeout=110))

    check_registration(None)
    identity = browser("preview")["id"]
    if not re.fullmatch("[a-p]{32}", identity):
        raise RuntimeError("Invalid extension ID")
    try:
        subprocess.run(
            [str(SERVICE), "--register-browser", identity], env=env, check=True, timeout=60
        )
        check_registration(manifest)
        settings = json.loads(manifest.read_text("utf-8"))
        if settings["allowed_origins"] != [f"chrome-extension://{identity}/"]:
            raise RuntimeError("Unexpected native host permissions")
        delivery = browser("registered")
        if identity != delivery["id"]:
            raise RuntimeError("The unpacked extension ID changed")
        verify_database(env, delivery["url"])
    finally:
        subprocess.run([str(SERVICE), "--unregister-browser"], env=env, check=True, timeout=60)
        check_registration(None)
        if manifest.exists():
            raise RuntimeError("Native host manifest was not removed")
    if browser("unregistered")["id"] != identity or any((db.parent / "inbox").iterdir()):
        raise RuntimeError("Unregistered browser still delivered a message")
    print(f"{channel}: native delivery, import, deduplication and unregistration passed.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("channel", choices=["chromium", "msedge"])
    args = parser.parse_args()
    if (
        sys.platform != "win32"
        or os.getenv("GITHUB_ACTIONS") != "true"
        or os.getenv("RF_RUNNER_ENVIRONMENT") != "github-hosted"
        or os.getenv("RUNNER_OS") != "Windows"
    ):
        parser.error("Only run on a clean GitHub-hosted Windows runner")
    if not SERVICE.is_file():
        raise FileNotFoundError("Build the Windows application first")
    with tempfile.TemporaryDirectory(dir=os.environ["RUNNER_TEMP"], prefix="rf-native-") as tmp:
        verify(args.channel, Path(tmp))


if __name__ == "__main__":
    main()
