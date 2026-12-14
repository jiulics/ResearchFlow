"""Check translated PDFs with scientific notation, continuous paragraphs and real page assets."""

from io import BytesIO

import pytest
from pypdf import PdfReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

from researchflow.services import model, output

from .reading_fixture import paper as journal
from .test_translation import paper, wait

TITLE = "Synthetic journal"
SCIENCE = """时间同步与卡尔曼滤波（Kalman filter），mAP 为 93.5% [1, 3–5]。
误差 3.50 × 10⁻³，R² = 0.985，CO₂ 和 H₂O。
式 (3) xᵢ = ∑ⱼ wⱼ xⱼ ∈ ℝⁿ；β ≥ α，p < 0.05 & δ > 0.01。
∆t = −1.2 ms，2⁻⁴，θ₁ ≤ ϵ，∫₀¹ τ² dτ，$E=mc^2$。"""


def compact(text):
    return "".join(text.split())


def translation_text(pages, title):
    """Discard running page furniture while keeping every line of the translation."""
    body = []
    for page in pages:
        header, footer, *lines = page.extract_text().splitlines()
        assert "研流" in header and "ResearchFlow" in footer
        body.extend(line for line in lines if line.strip() != title)
    return "\n".join(body)


@pytest.mark.parametrize("paired", [True, False])
def test_scientific_glyphs_and_long_identifiers_survive_both_exports(paired):
    source = journal(count=6)
    original = PdfReader(BytesIO(source))
    reference = "[1] A. Example, Optical fusion. 2026, 10(4), 214–226."
    doi = "https://doi.org/10.5555/" + "abc-1234-" * 32 + "end"
    text = SCIENCE + "\n\n" + reference + "\n" + doi
    rows = [
        {"page": 2, "translated": text, "language": "中文"},
        {"page": 6, "translated": "Second translation.", "language": "中文"},
    ]
    data = output.translated_pdf(TITLE, rows, source if paired else None)
    exported = PdfReader(BytesIO(data))
    assert len(exported.pages) == 2 + 2 * paired
    body = translation_text([exported.pages[int(paired)]], TITLE)
    assert "\x00" not in body
    assert compact(body) == compact(text)
    assert "Second translation." in exported.pages[-1].extract_text()
    if paired:
        for src, dst in [(1, 0), (5, 2)]:
            before, after = original.pages[src], exported.pages[dst]
            assert before.cropbox == after.cropbox and before.rotation == after.rotation
            assert before.get_contents().get_data() == after.get_contents().get_data()
            assert before.images[0].data == after.images[0].data


def test_hash_numbers_are_not_markdown_headings():
    text = "#314 Experiment group\n#4b78aa\n## Results\n\n#560-02 data file"
    page = PdfReader(BytesIO(output.typeset(TITLE, text))).pages[0]
    lines = translation_text([page], TITLE).splitlines()
    assert lines == ["#314 Experiment group", "#4b78aa", "Results", "#560-02 data file"]


def test_scientific_symbols_also_work_with_the_cid_fallback(monkeypatch):
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    monkeypatch.setattr(output, "font_name", lambda: "STSong-Light")
    reader = PdfReader(BytesIO(output.typeset(TITLE, SCIENCE)))
    assert compact(translation_text(reader.pages, TITLE)) == compact(SCIENCE)


@pytest.mark.parametrize("prefix", ["", "实验复现记录。"])
def test_continuous_english_paragraph_keeps_word_boundaries_on_every_page(
    client, monkeypatch, prefix
):
    text = prefix + "The sequence of independent observations is long. " * 240 + "Final phrase."
    monkeypatch.setattr(model, "complete", lambda *_: text)
    base = paper(client)
    job = client.post(base + "/translate", json={"page": 1, "language": "英文"})
    wait(client, job.json()["id"])
    response = client.get(base + "/export", params={"format": "pdf", "language": "英文"})
    assert response.is_success
    exported = PdfReader(BytesIO(response.content))
    assert len(exported.pages) >= 4
    body = translation_text(exported.pages, "ResearchFlow Test")
    assert " ".join(body.split()) == text


def test_mixed_paragraphs_do_not_inject_spaces_into_terms_on_continuation_pages():
    phrase = "在采样频率为 30 Hz 的条件下，时间同步和卡尔曼滤波（Kalman filter）可融合多源观测。研究者使用 mAP 作为评价指标，见文献 [12]。"
    text = phrase * 125
    pages = PdfReader(BytesIO(output.typeset(TITLE, text))).pages
    assert len(pages) >= 4
    body = translation_text(pages, TITLE)
    assert compact(body) == compact(text)
    for line in body.splitlines():
        assert line.strip() in text
