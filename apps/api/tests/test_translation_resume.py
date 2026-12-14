"""Revisit earlier OCR text using the exact saved translation, including manual corrections."""

from io import BytesIO

import pytest
from pypdf import PdfReader

from researchflow.services import model
from researchflow.store import database

from .test_translation import paper, wait
from .test_translation_revisions import edit, read
from .test_translation_writeback import start


def change_model(client, name):
    config = {"url": "http://127.0.0.1:11434/v1", "model": name}
    assert client.put("/api/model", json=config).is_success


def change_text(client, base, text):
    assert client.put(base + "/pages/1", json={"body": text}).is_success


def tie_timestamps():
    with database() as db:
        db.execute("UPDATE translations SET updated_at=CURRENT_TIMESTAMP")


def drafts():
    with database() as db:
        return dict(db.execute("SELECT original,translated FROM translations WHERE page=1"))


def assert_exports(client, base, visible, hidden):
    for fmt in ["txt", "md", "pdf", "paired"]:
        output = client.get(base + "/export?format=" + fmt)
        assert output.is_success
        if fmt in ("pdf", "paired"):
            pages = PdfReader(BytesIO(output.content)).pages
            text = pages[1 if fmt == "paired" else 0].extract_text()
        else:
            text = output.text
        assert visible in text and hidden not in text


@pytest.mark.parametrize("paragraphs", [False, True])
def test_resume_restores_the_right_corrected_ocr_draft_and_export(client, monkeypatch, paragraphs):
    base = paper(client)
    calls = []

    def provider(system, text, cfg):
        calls.append(text)
        return "machine: " + text

    monkeypatch.setattr(model, "complete", provider)
    text_a = "Source A\n\n   Next paragraph"
    text_b = "Source B"
    for text, correction in [(text_a, "人工稿甲"), (text_b, "人工稿乙")]:
        change_text(client, base, text)
        wait(client, start(client, base, paragraphs=paragraphs))
        assert edit(client, base, read(client, base), correction).is_success
    tie_timestamps()
    before = drafts()
    assert set(before.values()) == {"人工稿甲", "人工稿乙"}
    for text, visible, hidden in [
        (text_a, "人工稿甲", "人工稿乙"),
        (text_b, "人工稿乙", "人工稿甲"),
    ]:
        change_text(client, base, text)
        assert read(client, base)["source_changed"]
        calls.clear()
        wait(client, start(client, base, all_pages=True))
        # Force a timestamp tie even if the test host crossed a second boundary.
        tie_timestamps()
        active = read(client, base)
        assert active["translated"] == visible and not active["source_changed"]
        assert drafts() == before
        assert calls == (["Precision rises after training"] if text == text_a else [])
        assert_exports(client, base, visible, hidden)


def test_resume_does_not_reactivate_another_model_or_undo_an_explicit_refresh(client, monkeypatch):
    base = paper(client)
    monkeypatch.setattr(model, "complete", lambda system, text, cfg: cfg["model"] + ":" + text)
    change_model(client, "first")
    change_text(client, base, "A")
    wait(client, start(client, base))
    assert edit(client, base, read(client, base), "校订甲").is_success
    change_model(client, "second")
    change_text(client, base, "B")
    wait(client, start(client, base))
    change_text(client, base, "A")
    wait(client, start(client, base, all_pages=True))
    assert read(client, base)["translated"] == "second:A"
    assert edit(client, base, read(client, base), "校订乙").is_success
    change_model(client, "first")
    wait(client, start(client, base, all_pages=True))
    assert read(client, base)["translated"] == "校订乙"
    wait(client, start(client, base, refresh=True))
    assert read(client, base)["translated"] == "first:A"


def test_ocr_word_boundaries_are_significant_in_paragraph_cache(client, monkeypatch):
    base = paper(client)
    monkeypatch.setattr(model, "complete", lambda system, text, cfg: "Machine: " + text)
    change_text(client, base, "now here")
    wait(client, start(client, base, paragraphs=True))
    assert edit(client, base, read(client, base), "第一份校订").is_success
    change_text(client, base, "nowhere")
    assert read(client, base)["source_changed"]
    wait(client, start(client, base, all_pages=True))
    assert read(client, base)["translated"] == "Machine: nowhere"
    assert drafts() == {"now here": "第一份校订", "nowhere": "Machine: nowhere"}
