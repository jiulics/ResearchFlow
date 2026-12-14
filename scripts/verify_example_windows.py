"""Exercise the offline project through the actual packaged service and session."""

import json
from io import BytesIO
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener
from zipfile import ZipFile


def verify_example(port: int, secret: str) -> None:
    url = f"http://127.0.0.1:{port}/api"
    headers = {"X-ResearchFlow-Session": secret, "Content-Type": "application/json"}
    opener = build_opener(ProxyHandler({}))

    def fetch(path: str, method: str = "GET", data: bytes | None = None) -> bytes:
        request = Request(url + path, data, headers, method=method)
        with opener.open(request, timeout=45) as response:
            return response.read()

    root = Path(__file__).resolve().parents[1] / "examples"
    logs = {
        name: (root / name / "results.csv").read_text("utf-8") for name in ("baseline", "augment")
    }
    session = json.loads(fetch("/example", "POST", json.dumps(logs).encode()))
    headers["X-ResearchFlow-Example"] = session["id"]
    try:
        guide = json.loads(fetch("/example"))
        if len(json.loads(fetch("/runs"))) != 2 or not fetch("/papers/1/pdf").startswith(b"%PDF"):
            raise RuntimeError("The packaged example did not load its runs or PDF")
        translations = json.loads(fetch("/reading/1/1/translations"))
        if "验证集划分" not in translations[0]["translated"]:
            raise RuntimeError("Translation did not match the example paper")
        export = f"/documents/{guide['report']}/export?format="
        if not fetch(export + "pdf").startswith(b"%PDF"):
            raise RuntimeError("The packaged comparison report could not be typeset")
        report = fetch(export + "docx")
        with ZipFile(BytesIO(report)) as archive:
            if not any(name.startswith("word/media/") for name in archive.namelist()):
                raise RuntimeError("The packaged figure is missing from Word")
            xml = archive.read("word/document.xml")
            if not all(item in xml for item in (b"<w:tbl>", b"0.1166", b"0.7264", b"0.6098")):
                raise RuntimeError("The editable table or one of its original results is missing")
    finally:
        fetch("/example", "DELETE")
        del headers["X-ResearchFlow-Example"]
    if any(json.loads(fetch(path)) for path in ("/runs", "/papers", "/projects", "/documents")):
        raise RuntimeError("Example records leaked into the personal workspace")
    print("Packaged offline project passed PDF, translation, Word and isolation checks.")
