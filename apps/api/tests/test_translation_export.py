"""A bilingual export must never attach an old translation to revised OCR text."""

from io import BytesIO

import pytest
from docx import Document
from docx.oxml.ns import qn

from researchflow.services import model

from .test_translation import paper, wait
from .test_translation_writeback import start


def word(client, base, **params):
    response = client.get(base + "/export", params={"format": "docx", **params})
    assert response.status_code == 200, response.text[:180]
    assert response.headers["content-type"].endswith("wordprocessingml.document")
    return Document(BytesIO(response.content))


def translate(client, monkeypatch):
    base = paper(client)
    monkeypatch.setattr(model, "complete", lambda _, prompt, cfg: "译文 " + prompt)
    wait(client, start(client, base, all_pages=True))
    return base


def test_word_includes_source_pages_and_verifiable_pdf_hash(client, monkeypatch):
    base = translate(client, monkeypatch)
    doc = word(client, base)
    body = "\n".join(p.text for p in doc.paragraphs)
    sha = client.get(base + "/translations").json()[0]["sha"]
    assert sha in body and "ResearchFlow Test" in body
    assert "原文第 1 页" in body and "原文第 2 页" in body
    for style in ("Title", "Heading 1", "Normal"):
        fonts = doc.styles[style].element.rPr.rFonts
        assert fonts.get(qn("w:eastAsia")) == "Microsoft YaHei"
        assert fonts.get(qn("w:eastAsiaTheme")) is None
    assert len(doc.tables) == 2
    for grid, original in zip(
        doc.tables, ("Experiments in the orchard", "Precision rises after training"), strict=True
    ):
        assert grid.rows[0]._tr.find(".//" + qn("w:tblHeader")) is not None
        assert grid.cell(1, 0).text == original
        assert grid.cell(1, 1).text == "译文 " + original


def test_paragraph_pairs_fall_back_to_one_row_after_restructuring(client, monkeypatch):
    base = paper(client)
    original = "First α² = 0.87 [4]\n\nSecond paragraph."
    assert client.put(base + "/pages/1", json={"body": original}).is_success
    monkeypatch.setattr(model, "complete", lambda _, prompt, cfg: "汉译 " + prompt)
    wait(client, start(client, base, paragraphs=True))
    doc = word(client, base)
    grid = doc.tables[0]
    assert len(grid.rows) == 3
    assert grid.cell(1, 1).text == "汉译 First α² = 0.87 [4]"
    assert grid.cell(2, 0).text == "Second paragraph."
    assert "OCR" in " ".join(p.text for p in doc.paragraphs)
    latest = client.get(base + "/translations").json()[0]
    edited = "重排正文 & <素材>\x0c " + "第 2 节 [4]。 " * 300
    result = client.put(
        base + "/translations/1", json={"fingerprint": latest["fingerprint"], "translated": edited}
    )
    assert result.is_success
    doc = word(client, base)
    assert "整页对照" in " ".join(p.text for p in doc.paragraphs)
    assert len(doc.tables[0].rows) == 2
    assert doc.tables[0].cell(1, 0).text == original
    assert doc.tables[0].cell(1, 1).text == edited.replace("\x0c", "\\x0c")


@pytest.mark.parametrize("kind", ["paired", "pdf", "md", "txt", "docx"])
def test_changed_source_needs_explicit_partial_export(client, monkeypatch, kind):
    base = translate(client, monkeypatch)
    assert client.put(base + "/pages/1", json={"body": "A revised first page."}).is_success
    url = base + "/export?format=" + kind
    conflict = client.get(url)
    assert conflict.status_code == 409
    assert "第 1 页" in conflict.json()["detail"]
    partial = client.get(url + "&current_only=true")
    assert partial.status_code == 200
    if kind == "docx":
        doc = Document(BytesIO(partial.content))
        headers = "\n".join(p.text for p in doc.paragraphs)
        assert "原文第 1 页" not in headers and "原文第 2 页" in headers
        assert len(doc.tables) == 1
    if kind in {"txt", "md"}:
        assert "orchard" not in partial.text and "Precision" in partial.text
    assert client.put(base + "/pages/2", json={"body": "A new second page."}).is_success
    assert client.get(url + "&current_only=true").status_code == 409
    assert len(client.get(base + "/translations").json()) == 2
    wait(client, start(client, base, all_pages=True))
    assert client.get(url).status_code == 200
