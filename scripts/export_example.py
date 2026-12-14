"""Publish the built-in project's reports using the same exporters as the application."""

import os
import sys
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

from fastapi.testclient import TestClient
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))


def export(client: TestClient, logs: dict[str, str]) -> dict[str, bytes]:
    created = client.post("/api/example", json=logs)
    created.raise_for_status()
    headers = {"X-ResearchFlow-Example": created.json()["id"]}
    try:
        guide = client.get("/api/example", headers=headers)
        guide.raise_for_status()
        path = f"/api/documents/{guide.json()['report']}/export"
        files = {}
        for extension in ("pdf", "docx"):
            report = client.get(path, headers=headers, params={"format": extension})
            report.raise_for_status()
            files[extension] = report.content
        reader = urlsplit(guide.json()["reader"])
        paper = int(reader.path.split("/")[-1])
        version = int(parse_qs(reader.query)["version"][0])
        for key, kind in (("paired", "paired"), ("word", "docx")):
            bilingual = client.get(
                f"/api/reading/{paper}/{version}/export",
                params={"language": "中文", "format": kind},
                headers=headers,
            )
            bilingual.raise_for_status()
            files[key] = bilingual.content
        return files
    finally:
        client.delete("/api/example", headers=headers).raise_for_status()


def verify(reports: dict[str, bytes], logs: dict[str, str]) -> None:
    bilingual = PdfReader(BytesIO(reports["paired"]))
    original = bilingual.pages[0].extract_text()
    translated = "".join(page.extract_text() for page in list(bilingual.pages)[1:])
    if "Both runs use the same validation split and training seed." not in original:
        raise ValueError("Missing original evaluation paragraph")
    if "两次实验使用相同的验证集划分和训练种子。" not in "".join(translated.split()):
        raise ValueError("Missing matching Chinese text")
    if not bilingual.outline or "原文第 1 页" not in bilingual.outline[0].title:
        raise ValueError("Missing source page bookmark")

    from docx import Document

    book = Document(BytesIO(reports["word"]))
    rows = [[cell.text for cell in row.cells] for table in book.tables for row in table.rows]
    pair = [
        "Both runs use the same validation split and training seed.",
        "两次实验使用相同的验证集划分和训练种子。",
    ]
    if pair not in rows or not any("SHA-256" in p.text for p in book.paragraphs):
        raise ValueError("Missing bilingual cells or source information in Word")

    digests = [sha256(data.encode()).hexdigest() for data in logs.values()]
    with ZipFile(BytesIO(reports["docx"])) as book:
        word = book.read("word/document.xml").decode()
        if "<w:tbl>" not in word or not any(p.startswith("word/media/") for p in book.namelist()):
            raise ValueError("Missing native Word table or chart")
    pdf = PdfReader(BytesIO(reports["pdf"]))
    text = "".join(page.extract_text() for page in pdf.pages)
    if not any(page.images for page in pdf.pages):
        raise ValueError("Missing chart in the PDF")
    for value in ["0.7264", "0.6098", "0.1166", "Orchard", *digests]:
        if value not in "".join(text.split()) or value not in word:
            raise ValueError(f"Missing source or value in exported reports: {value}")


def main() -> None:
    logs = {
        name: (ROOT / "examples" / name / "results.csv").read_text(encoding="utf-8")
        for name in ("baseline", "augment")
    }
    with (
        TemporaryDirectory() as folder,
        patch.dict(os.environ, RESEARCHFLOW_DB=f"{folder}/demo.db"),
    ):
        from researchflow.main import app

        with TestClient(app) as client:
            reports = export(client, logs)
    verify(reports, logs)
    destination = ROOT / "dist"
    destination.mkdir(exist_ok=True)
    names = {"paired": "bilingual.pdf", "word": "bilingual.docx"}
    for extension, content in reports.items():
        name = names.get(extension, f"example.{extension}")
        output = destination / f"ResearchFlow-{name}"
        output.write_bytes(content)
        print(f"{sha256(content).hexdigest()}  {output.name}")


if __name__ == "__main__":
    main()
