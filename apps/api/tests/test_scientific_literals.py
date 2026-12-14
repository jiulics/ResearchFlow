"""Cross-client translation contracts and synthetic, offline paragraph jobs."""

import json
from pathlib import Path
from time import perf_counter

import pytest

from researchflow.services import model
from researchflow.services.scientific_literals import LITERAL
from researchflow.services.translation_markers import translate_block

from .test_translation import paper, wait
from .test_translation_revisions import edit, read
from .test_translation_writeback import finish, start

FIXTURE = Path(__file__).resolve().parents[3] / "tests/fixtures/scientific-literals.json"
CASES = json.loads(FIXTURE.read_text("utf-8"))
CONFIG = {"glossary": ""}


@pytest.mark.parametrize("case", CASES)
def test_reader_and_translator_share_literal_boundaries(case):
    assert LITERAL.findall(case["text"]) == case["literals"]


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Table 3 (b), Fig.2(a): +1.2 × 10⁻³ m/s²", ["3 (b)", "2(a)", "+1.2 × 10⁻³ m/s²"]),
        ("H₂O, H₂SO₄, F₁, x₁ and mAP@0.5:0.95", ["H₂O", "H₂SO₄", "F₁", "x₁", "mAP@0.5:0.95"]),
        ("The F_1 and R^2 vary with n_{2}.", ["F_1", "R^2", "n_{2}"]),
        ("数值 ９３.５％，图２(a) 和 [１, ３–５]。", ["９３.５％", "２(a)", "[１, ３–５]"]),
        ("Use 2 signals, 3 meters, 4 bits or 5 new units.", ["2", "3", "4", "5"]),
        ("Use 2 as a baseline to compare mAP and IoU.", ["2", "mAP", "IoU"]),
        ("测得 4.8GHz与 25 °C，温差 3 K。", ["4.8GHz", "25 °C", "3 K"]),
        ("0.3e-5 ms, 1.2 × 10^{-4} V, 2.5 kg/m³", ["0.3e-5 ms", "1.2 × 10^{-4} V", "2.5 kg/m³"]),
    ],
)
def test_scientific_symbols_without_consuming_surrounding_words(text, expected):
    assert LITERAL.findall(text) == expected


def test_punctuation_only_around_literals_needs_no_translation(monkeypatch):
    monkeypatch.setattr(model, "complete", lambda *_: pytest.fail("no prose"))
    raw = "F1: 93.5 ± 0.4% · 4.8 GHz [1, 3–5]."
    assert translate_block(raw, "中文", CONFIG) == raw


def test_preserve_equation_whitespace_when_normalizing_model_paragraph_breaks(monkeypatch):
    equation = "\\begin{align*}\nx &= 2\\\\\n  \ny &= 3\n\\end{align*}"
    monkeypatch.setattr(model, "complete", lambda *_: "请看\n\n⟦1⟧。")
    assert translate_block("See " + equation, "中文", CONFIG) == "请看\n" + equation + "。"


def test_only_prose_reaches_the_model_and_locked_text_survives_export(client, monkeypatch):
    base = paper(client)
    source = "\n\n".join(row["text"] for row in CASES)
    assert client.put(base + "/pages/1", json={"body": source}).is_success
    prompts = []

    def translate(_system, text, _cfg):
        prompts.append(text)
        return "译文 " + text.replace(" GHz", " MHz").replace("CO₂", "CO2").replace(" ± ", " to ")

    monkeypatch.setattr(model, "complete", translate)
    wait(client, start(client, base, paragraphs=True))
    assert prompts[0] == "Accuracy rose to ⟦1⟧ at ⟦2⟧."
    assert prompts[2] == "We report ⟦1⟧, ⟦2⟧, ⟦3⟧ and ⟦4⟧ in Fig. ⟦5⟧ ⟦6⟧."
    assert prompts[4] == "We ran ⟦1⟧ models for ⟦2⟧ epochs and found ⟦3⟧ errors."
    saved = read(client, base)
    assert saved["translated"] == "\n\n".join("译文 " + row["text"] for row in CASES)
    assert saved["translated"] in client.get(base + "/export?format=txt").text


@pytest.mark.parametrize("extra", ["，第1步", "，另有 99.9%", "，重复 4.8 GHz"])
def test_unmarked_additions_remain_available_for_human_review(client, monkeypatch, extra):
    base = paper(client)
    assert client.put(base + "/pages/1", json={"body": "Use 4.8 GHz."}).is_success
    monkeypatch.setattr(model, "complete", lambda *_: "使用 ⟦1⟧" + extra)
    wait(client, start(client, base, paragraphs=True))
    saved = read(client, base)
    assert saved["translated"] == "使用 4.8 GHz" + extra
    assert edit(client, base, saved, "人工校订 4.8 GHz").is_success
    wait(client, start(client, base, paragraphs=True))
    assert read(client, base)["translated"] == "人工校订 4.8 GHz"


@pytest.mark.parametrize("invalid", ["遗漏", "改写 ⟦9⟧", "重复 ⟦1⟧ ⟦1⟧"])
def test_bad_markers_cannot_erase_a_correction(client, monkeypatch, invalid):
    base = paper(client)
    assert client.put(base + "/pages/1", json={"body": "Error: 1.2 × 10⁻³."}).is_success
    monkeypatch.setattr(model, "complete", lambda *_: "误差为 ⟦1⟧。")
    wait(client, start(client, base, paragraphs=True))
    assert edit(client, base, read(client, base), "已校订为 1.2 × 10⁻³").is_success
    before = read(client, base)
    monkeypatch.setattr(model, "complete", lambda *_: invalid)
    result = finish(client, start(client, base, paragraphs=True, refresh=True))
    assert result["state"] == "failed" and "标记" in result["message"]
    assert read(client, base) == before
    assert before["translated"] in client.get(base + "/export?format=md").text


def test_near_limit_malformed_ocr_and_repeated_measurements_are_bounded():
    start_time = perf_counter()
    assert LITERAL.findall(r"\[" * 15000) == []
    assert LITERAL.findall(r"\begin{align}" * 2000) == []
    assert LITERAL.findall("1" * 30000) == ["1" * 30000]
    assert LITERAL.findall("H₂" * 14999 + "zz") == []
    assert LITERAL.findall("1.2 × 10⁻³ V; " * 1900) == ["1.2 × 10⁻³ V"] * 1900
    assert perf_counter() - start_time < 2.0
