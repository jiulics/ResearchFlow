"""Protect scientific literals even when a model echoes the instruction itself."""

import pytest
from fastapi import HTTPException

from researchflow.services import model
from researchflow.services.translation_markers import translate_block

CFG = {"glossary": "seed = 随机种子"}


def test_only_pass_placeholders_to_an_actual_numbered_paragraph(monkeypatch):
    def provider(instructions, text, cfg):
        assert "⟦" not in instructions and "占位符" not in instructions
        assert "随机种子" in instructions
        assert text == "Orchard apples"
        return "果园里的苹果"

    monkeypatch.setattr(model, "complete", provider)
    assert translate_block("Orchard apples", "中文", CFG) == "果园里的苹果"


@pytest.mark.parametrize(
    "reply",
    [
        "⟦数字⟧",
        "精度是 ⟦1⟧。",
        "精度是 ⟦1⟧ ⟦1⟧。",
        "精度是 ⟦1⟧ ⟦2⟧ ⟦3⟧。",
        "精度是 ⟦1⟧ ⟦2⟧ ⟦数字⟧。",
        "⟦1⟧ ⟦2⟧",
    ],
)
def test_reject_missing_or_invented_literals(monkeypatch, reply):
    monkeypatch.setattr(model, "complete", lambda *_: reply)
    with pytest.raises(HTTPException) as error:
        translate_block("Accuracy was 93.5% [12].", "中文", CFG)
    assert error.value.status_code == 422


def test_reorder_by_original_token_and_keep_literal_brackets(monkeypatch):
    def provider(instructions, prompt, cfg):
        assert "⟦数字⟧" not in instructions
        assert prompt == "Use ⟦1⟧ for ⟦2⟧ and ⟦3⟧."
        return "对 ⟦2⟧ 和 ⟦3⟧ 使用 ⟦1⟧。"

    monkeypatch.setattr(model, "complete", provider)
    assert (
        translate_block("Use $x^2$ for [8] and ⟦1⟧.", "中文", CFG) == "对 [8] 和 ⟦1⟧ 使用 $x^2$。"
    )
