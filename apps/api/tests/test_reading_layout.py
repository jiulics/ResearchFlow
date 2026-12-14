"""Synthetic two-column, glossary ownership and translation overflow checks."""

from io import BytesIO

from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from researchflow.services import model
from researchflow.services.columns import read_columns
from researchflow.services.output import translated_pdf

from .test_translation import paper


def test_two_columns_read_down_each_side():
    stream = BytesIO()
    pdf = Canvas(stream, pagesize=(600, 800))
    for index in range(10):
        pdf.drawString(45, 720 - 30 * index, f"Left {index}")
        pdf.drawString(310, 720 - 30 * index, f"Right {index}")
    pdf.save()
    text = read_columns(PdfReader(stream).pages[0])
    assert text.index("Left 9") < text.index("Right 0")


def test_project_glossary_requires_membership(client, monkeypatch):
    base = paper(client)
    client.post("/api/projects", json={"name": "Orchard"})
    glossary = {"body": "orchard = 果园"}
    assert client.put("/api/glossaries/1", json=glossary).json() == glossary
    body = {"page": 1, "selection": "orchard", "project_id": 1}
    assert client.post(base + "/translate", json=body).status_code == 422
    client.patch("/api/papers/1", json={"project_ids": [1]})

    def complete(system, prompt, cfg):
        assert glossary["body"] in system and prompt == "orchard"
        return "果园"

    monkeypatch.setattr(model, "complete", complete)
    assert client.post(base + "/translate", json=body).json()["translated"] == "果园"


def test_long_translation_keeps_original_page_reference():
    rows = [dict(page=2, language="中文", translated="合成测试文本。\n" * 90)]
    pages = PdfReader(BytesIO(translated_pdf("长段落", rows, None))).pages
    assert len(pages) > 1
    assert all("2" in page.extract_text() for page in pages)
