"""Exercise the offline project through the actual packaged service and session."""

import json
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.request import ProxyHandler, Request, build_opener
from xml.etree.ElementTree import fromstring
from zipfile import ZipFile


def verify_bilingual(fetch, original: bytes, record: dict) -> None:
    url = "/reading/1/1/export?format="
    digest = sha256(original).hexdigest()
    if record["sha"] != digest or not fetch(url + "paired").startswith(b"%PDF"):
        raise RuntimeError("The paired PDF or its translation source is missing")
    with ZipFile(BytesIO(fetch(url + "docx"))) as archive:
        body = fromstring(archive.read("word/document.xml"))
    if digest not in "".join(body.itertext()):
        raise RuntimeError("The bilingual document is missing its original PDF hash")
    rows = [
        tuple("".join(cell.itertext()) for cell in row.findall("{*}tc"))
        for row in body.findall(".//{*}tr")[1:]
    ]
    expected = list(
        zip(record["original"].split("\n\n"), record["translated"].split("\n\n"), strict=True)
    )
    if rows != expected:
        raise RuntimeError("The installed Word exporter changed the original or translated text")
    print(f"Installed bilingual PDF and Word exports verified {len(rows)} paragraph pairs.")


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
        original = fetch("/papers/1/pdf")
        if len(json.loads(fetch("/runs"))) != 2 or not original.startswith(b"%PDF"):
            raise RuntimeError("The packaged example did not load its runs or PDF")
        translations = json.loads(fetch("/reading/1/1/translations"))
        if "验证集划分" not in translations[0]["translated"]:
            raise RuntimeError("Translation did not match the example paper")
        verify_bilingual(fetch, original, translations[0])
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
