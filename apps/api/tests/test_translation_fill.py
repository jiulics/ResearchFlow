"""Fill gaps only, even if the model, glossary or page layout changed mid-project."""

from threading import Event

import pytest
from fastapi import HTTPException

from researchflow.services import model, translation_batch

from .test_translation import paper, wait
from .test_translation_revisions import edit, read
from .test_translation_writeback import finish, start

REQUEST = {"all_pages": True, "paragraphs": True, "fill_missing": True}


def fill(client, base, **options):
    return wait(client, start(client, base, **REQUEST, **options))["result"]


def recorder(monkeypatch):
    prompts = []

    def translate(system, prompt, cfg):
        prompts.append(prompt)
        return "译 " + prompt

    monkeypatch.setattr(model, "complete", translate)
    return prompts


def test_fill_preserves_edited_page_from_another_model_and_translates_only_missing(
    client, monkeypatch
):
    base = paper(client)
    prompts = recorder(monkeypatch)
    wait(client, start(client, base))
    assert edit(client, base, read(client, base), "我校订的果园研究").is_success
    before = read(client, base)
    settings = {"url": "http://127.0.0.1:11434/v1", "model": "another", "glossary": "tree = 树"}
    assert client.put("/api/model", json=settings).is_success
    prompts.clear()
    report = fill(client, base)
    assert prompts == ["Precision rises after training"]
    assert report == {"empty": [], "preserved": 1, "rejected": []}
    rows = client.get(base + "/translations").json()
    assert rows[0]["translated"] == "我校订的果园研究"
    assert rows[0]["fingerprint"] == before["fingerprint"]
    assert rows[1]["translated"].endswith(prompts[0])
    assert fill(client, base)["preserved"] == 2
    assert len(prompts) == 1
    assert fill(client, base, language="德文")["preserved"] == 0
    assert len(prompts) == 3


def test_changed_ocr_is_refilled_and_failed_paragraph_does_not_block_later_pages(
    client, monkeypatch
):
    base = paper(client)
    recorder(monkeypatch)
    wait(client, start(client, base))
    new = "The accuracy was 93.5% [12]."
    assert client.put(base + "/pages/1", json={"body": new}).is_success
    monkeypatch.setattr(model, "complete", lambda *_: "标记被错误移除")
    result = fill(client, base)
    assert result["preserved"] == 0
    assert [failure["page"] for failure in result["rejected"]] == [1]
    assert "标记" in result["rejected"][0]["reason"]
    rows = client.get(base + "/translations?editing=true").json()
    assert rows[0]["source_changed"] and rows[0]["original"] != new
    assert rows[1]["original"] == "Precision rises after training"
    retry = recorder(monkeypatch)
    assert fill(client, base) == {"empty": [], "preserved": 1, "rejected": []}
    assert len(retry) == 1
    assert read(client, base)["translated"] == "译 " + new


def test_another_window_saving_an_upcoming_page_keeps_its_text(client, monkeypatch):
    base = paper(client)
    started, proceed = Event(), Event()
    prompts = []

    def translate(system, prompt, cfg):
        prompts.append(prompt)
        if "orchard" in prompt:
            started.set()
            assert proceed.wait(10)
        return "另一窗口 " + prompt

    monkeypatch.setattr(model, "complete", translate)
    first = start(client, base, **REQUEST)
    try:
        assert started.wait(5)
        wait(client, start(client, base, page=2))
    finally:
        proceed.set()
    assert wait(client, first)["result"]["preserved"] == 1
    assert prompts == ["Experiments in the orchard", "Precision rises after training"]


@pytest.mark.parametrize(
    "change", [{"all_pages": False}, {"selection": "passage"}, {"refresh": True}]
)
def test_fill_is_only_for_resumable_whole_document_translation(client, change, monkeypatch):
    recorder(monkeypatch)
    data = {"page": 1, **REQUEST, **change}
    assert client.post(paper(client) + "/translate", json=data).status_code == 422


def test_recheck_after_parsing_catches_a_new_correction_from_another_window(client, monkeypatch):
    base = paper(client)
    prompts = recorder(monkeypatch)
    original = translation_batch.originals

    def read_while_saving(doc, number, reader):
        text = original(doc, number, reader)
        if number == 1:
            wait(client, start(client, base))
            assert edit(client, base, read(client, base), "稍后保存的校订").is_success
        return text

    monkeypatch.setattr(translation_batch, "originals", read_while_saving)
    assert fill(client, base)["preserved"] == 1
    assert len(prompts) == 2
    assert read(client, base)["translated"] == "稍后保存的校订"


def test_fill_stops_after_a_provider_outage(client, monkeypatch):
    base = paper(client)
    calls = []

    def broken(system, prompt, cfg):
        calls.append(prompt)
        raise HTTPException(502, "模型连接中断")

    monkeypatch.setattr(model, "complete", broken)
    outcome = finish(client, start(client, base, **REQUEST))
    assert outcome["state"] == "failed" and outcome["message"] == "模型连接中断"
    assert len(calls) == 1
    assert client.get(base + "/translations").json() == []
