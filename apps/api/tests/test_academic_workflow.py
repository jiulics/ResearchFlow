"""Verify the reading/translation/export pipeline using local synthetic materials only."""

from hashlib import sha256
from io import BytesIO

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from researchflow.services import model
from researchflow.services.paragraphs import layout

from .academic_sample import PAGES, TITLE, paper
from .test_bilingual_layout import compact, translation_text
from .test_ocr_editing import path
from .test_translation import wait
from .test_translation_export import word
from .test_translation_writeback import start


@pytest.fixture(scope="module")
def sample():
    return paper()


@pytest.fixture
def article(client, sample):
    files = {"file": ("proceedings.pdf", sample, "application/pdf")}
    response = client.post("/api/papers/import", files=files)
    assert response.status_code == 201
    doc = response.json()
    assert doc["page_count"] == len(PAGES)
    assert doc["sha256"] == sha256(sample).hexdigest()
    return path(doc)


def test_scientific_text_and_paragraph_order_through_reader(client, article):
    for page, passages in enumerate(PAGES, 1):
        result = client.get(f"{article}/paragraphs/{page}").json()
        assert result["layout"] == ("single" if page == 2 else "double")
        items = result["items"]
        assert [item["column"] for item in items] == [part.column for part in passages]
        for item, part in zip(items, passages, strict=True):
            assert item["original"] == part.original
            assert len(item["rects"]) == len(part.lines)
        native = client.get(f"{article}/pages/{page}").json()
        assert not native["ocr"]
        assert " ".join(native["body"].split()) == " ".join(p.original for p in passages)


def test_separate_labels_close_to_the_gutter_are_not_spanning_captions():
    stream = BytesIO()
    canvas = Canvas(stream, pagesize=(600, 800), invariant=1)
    for y in [720, 625]:
        canvas.drawString(44, y, "Left")
        canvas.drawString(318, y, "Right")
    canvas.drawRightString(288, 580, "Fig. 7(a)")
    canvas.drawString(312, 580, "Fig. 7(c)")
    canvas.save()
    items = layout(PdfReader(stream).pages[0])["items"]
    assert [row["column"] for row in items] == ["left"] * 3 + ["right"] * 3
    assert [items[n]["original"] for n in (2, 5)] == ["Fig. 7(a)", "Fig. 7(c)"]


def expected(passage):
    if passage.original == "We sampled at 4.8 GHz for 5 ms.":
        return "采样历时 5 ms，频率为 4.8 GHz。"
    return "校验文本 " + passage.original


@pytest.fixture
def translated(client, article, monkeypatch):
    # One sentence deliberately swaps the placeholders. Other paragraphs are labeled echoes.
    prompts = []

    def deterministic(_instructions, prompt, _config):
        prompts.append(prompt)
        if prompt == "We sampled at ⟦1⟧ for ⟦2⟧.":
            return "采样历时 ⟦2⟧，频率为 ⟦1⟧。"
        return "校验文本 " + prompt

    monkeypatch.setattr(model, "complete", deterministic)
    job = start(client, article, all_pages=True, paragraphs=True)
    assert wait(client, job)["result"] == {"empty": []}
    assert prompts == [part.prompt for page in PAGES for part in page]
    rows = client.get(article + "/translations").json()
    for number, (row, passages) in enumerate(zip(rows, PAGES, strict=True), 1):
        assert row["page"] == number
        assert row["original"] == "\n\n".join(part.original for part in passages)
        assert row["translated"] == "\n\n".join(expected(part) for part in passages)
    return article


def verify_graphics(original, copy):
    assert original.mediabox == copy.mediabox and original.cropbox == copy.cropbox
    assert original.rotation == copy.rotation
    assert original.extract_text() == copy.extract_text()
    assert original.get_contents().get_data() == copy.get_contents().get_data()
    assert len(original.images) == len(copy.images) == 1
    assert original.images[0].data == copy.images[0].data


def verify_searchable(pages, number):
    # Translation pages repeat their source page, including every continuation page.
    for page in pages:
        header = page.extract_text().splitlines()[0]
        assert f"原文第 {number} 页" in header and "中文译文" in header
    text = translation_text(pages, TITLE)
    assert compact(text) == compact("".join(expected(part) for part in PAGES[number - 1]))
    assert "⟦" not in text and "\x00" not in text
    for term in {
        1: ["mAP50-95", "93.5 ± 0.4%", "[1, 3–5]", "$F_1=2pr/(p+r)$", "Fig. 2(a)"],
        2: ["CO₂", "H₂O", "1.2 × 10⁻³ mol/L", r"$D=\frac{x^2}{2t}$", "0.25 µm"],
        3: ["采样历时 5 ms", "4.8 GHz", "−2.4e−5", "Fig. 7(b)", "9.81 m/s²"],
    }[number]:
        assert term in text


def verify_reopened(client, payload, starts, paired):
    files = {"file": ("export.pdf", payload, "application/pdf")}
    response = client.post("/api/papers/import", files=files)
    assert response.status_code == 201
    base = path(response.json())
    terms = ["mAP50-95", "1.2 × 10⁻³ mol/L", "Fig. 7(b)"]
    for start_at, term in zip(starts, terms, strict=True):
        result = client.get(base + "/search", params={"q": term})
        assert result.is_success
        hits = [row["page"] for row in result.json()]
        expected_pages = [start_at + 1, start_at + 2] if paired else [start_at + 1]
        assert hits == expected_pages
    result = client.get(base + "/search", params={"q": "采样历时 5 ms"})
    assert [row["page"] for row in result.json()] == [starts[-1] + 1 + int(paired)]


@pytest.mark.parametrize("kind", ["paired", "pdf"])
def test_searchable_pdf_page_destinations_after_long_translation(client, sample, translated, kind):
    response = client.get(translated + "/export", params={"format": kind})
    assert response.is_success and response.headers["content-type"] == "application/pdf"
    exported = PdfReader(BytesIO(response.content))
    original = PdfReader(BytesIO(sample))
    parents = [entry for entry in exported.outline if not isinstance(entry, list)]
    assert len(parents) == len(PAGES)
    starts = [exported.get_destination_page_number(entry) for entry in parents]
    assert starts[0] == 0
    stops = starts[1:] + [len(exported.pages)]
    for i, (start_at, stop) in enumerate(zip(starts, stops, strict=True)):
        assert f"原文第 {i + 1} 页" in parents[i].title
        if kind == "paired":
            verify_graphics(original.pages[i], exported.pages[start_at])
            start_at += 1
            child = exported.outline[2 * i + 1][0]
            assert child.title == "中文译文"
            assert exported.get_destination_page_number(child) == start_at
        pages = list(exported.pages[start_at:stop])
        assert len(pages) >= (2 if i == 1 else 1)
        verify_searchable(pages, i + 1)
    verify_reopened(client, response.content, starts, kind == "paired")


def test_word_contains_every_source_and_translation_pair(client, sample, translated):
    doc = word(client, translated)
    text = "\n".join(p.text for p in doc.paragraphs)
    assert sha256(sample).hexdigest() in text
    for number, (table, passages) in enumerate(zip(doc.tables, PAGES, strict=True), 1):
        assert f"原文第 {number} 页" in text
        assert f"p. {number}" in table.cell(0, 0).text
        for row, part in zip(table.rows[1:], passages, strict=True):
            assert [cell.text for cell in row.cells] == [part.original, expected(part)]
