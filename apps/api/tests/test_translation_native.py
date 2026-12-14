"""Restore native pages, preserve matching corrections and discard outdated search hints."""

from io import BytesIO

import pytest
from reportlab.pdfgen.canvas import Canvas

from researchflow.services import model, page_edits, reading, translation_batch
from researchflow.services.paper_evidence import literature, matching_translations

from .test_fulltext import paper
from .test_ocr_editing import current, path, restore, save
from .test_paper_evidence import ask
from .test_parallel_reading import upload
from .test_translation import wait
from .test_translation_resume import assert_exports, drafts, tie_timestamps
from .test_translation_revisions import edit, read
from .test_translation_writeback import delayed, finish, start


def revert(client, url):
    result = restore(client, url, current(client, url))
    assert result.is_success, result.text
    return result.json()


@pytest.mark.parametrize("paragraphs", [True, False])
def test_restore_original_text_then_resume_correct_native_draft(client, monkeypatch, paragraphs):
    base = upload(client)
    url = base + "/pages/1"
    monkeypatch.setattr(model, "complete", lambda system, text, cfg: "译 " + text)
    wait(client, start(client, base, paragraphs=paragraphs))
    native = read(client, base)
    # Populating the page cache after paragraph translation must not invalidate a valid draft.
    assert current(client, url)["ocr"] == 0
    assert not read(client, base)["source_changed"]
    assert edit(client, base, native, "原生校订").is_success
    assert save(client, url, current(client, url), "OCR alternative").is_success
    wait(client, start(client, base))
    assert edit(client, base, read(client, base), "识别稿").is_success
    previous = read(client, base)
    before = drafts()
    assert revert(client, url)["ocr"] == 0
    changed = read(client, base)
    assert changed["source_changed"] and changed["revision"] != previous["revision"]
    assert edit(client, base, changed).status_code == 409
    calls = []

    def provider(system, text, cfg):
        calls.append(text)
        return "翻译 " + text

    monkeypatch.setattr(model, "complete", provider)
    wait(client, start(client, base, all_pages=True))
    tie_timestamps()
    assert calls == ["Summary page A"]
    assert read(client, base)["translated"] == "原生校订"
    assert not read(client, base)["source_changed"] and drafts() == before
    assert_exports(client, base, "原生校订", "识别稿")


def test_restore_scanned_page_to_empty_keeps_history_but_blocks_corrections(client, monkeypatch):
    base = path(paper(client, "Scan", [None]))
    url = base + "/pages/1"
    assert save(client, url, current(client, url), "OCR body").is_success
    monkeypatch.setattr(model, "complete", lambda *_: "译文")
    wait(client, start(client, base))
    assert revert(client, url)["body"] == ""
    old = read(client, base)
    assert old["source_changed"] and old["translated"] == "译文"
    assert edit(client, base, old).status_code == 409
    legacy = {"fingerprint": old["fingerprint"], "translated": "过期客户端修改"}
    assert client.put(base + "/translations/1", json=legacy).status_code == 409
    result = wait(client, start(client, base, all_pages=True))
    assert result["result"] == {"empty": [1]}
    assert drafts() == {"OCR body": "译文"}


def test_ocr_restore_during_translation_does_not_insert_the_ocr_result(client, monkeypatch):
    base = path(paper(client, "Scan", ["Native wording"]))
    url = base + "/pages/1"
    assert save(client, url, current(client, url), "OCR content").is_success
    result = delayed(client, monkeypatch, base, lambda: revert(client, url), paragraphs=True)
    assert result["state"] == "failed" and "原文" in result["message"]
    assert drafts() == {}


def test_native_visual_order_and_many_pages_use_only_one_reader(client, monkeypatch):
    # The PDF object stream writes the bottom line first. Paragraph layout reads top first.
    stream = BytesIO()
    pdf = Canvas(stream, invariant=1)
    for _ in range(16):
        pdf.drawString(50, 620, "Bottom paragraph")
        pdf.drawString(50, 710, "Top paragraph")
        pdf.showPage()
    pdf.save()
    key = client.post("/api/papers/import", files={"file": ("order.pdf", stream.getvalue())}).json()
    base = path(key)
    monkeypatch.setattr(model, "complete", lambda system, text, cfg: "译 " + text)
    wait(client, start(client, base, all_pages=True, paragraphs=True))
    assert client.get(base + "/search?q=bottom").is_success
    opened = []
    original = reading.open_reader

    def track(doc):
        opened.append(doc["id"])
        return original(doc)

    monkeypatch.setattr(reading, "open_reader", track)
    records = client.get(base + "/translations?editing=true").json()
    assert len(records) == 16 and not any(row["source_changed"] for row in records)
    assert len(opened) <= 1
    assert edit(client, base, records[0], "排版校订").is_success
    wait(client, start(client, base, all_pages=True))
    assert read(client, base)["translated"] == "排版校订"


def test_native_word_boundaries_never_match_an_older_translation_hint(client, monkeypatch):
    assert not list(matching_translations("nowhere", {"中文": ("now here", "旧检索词")}))
    base = path(paper(client, "Text", ["nowhere"]))
    url = base + "/pages/1"
    assert save(client, url, current(client, url), "now here").is_success
    monkeypatch.setattr(model, "complete", lambda *_: "旧检索词")
    wait(client, start(client, base))
    assert revert(client, url)["body"] == "nowhere"
    assert read(client, base)["source_changed"]
    doc = client.get("/api/papers/1").json()
    assert not any("旧检索词" in row.get("_hint", "") for row in literature(doc))


def test_bilingual_hint_links_the_exact_word_boundaries_and_keeps_snapshot(client, monkeypatch):
    base = path(paper(client, "Word boundaries", ["Native body"]))
    url = base + "/pages/1"
    assert save(client, url, current(client, url), "now here\n\nnowhere").is_success
    aliases = {"now here": "此时此地", "nowhere": "指向空处"}
    monkeypatch.setattr(model, "complete", lambda _, text, cfg: aliases[text])
    wait(client, start(client, base, paragraphs=True))
    item = ask(client, "指向空处")[0]
    assert item["text"] == "nowhere" and "paragraph=2" in item["path"]
    assert revert(client, url)["body"] == "Native body"
    assert client.get("/api/assistant").json()[0]["evidence"][0] == item


def test_plain_native_cached_pages_need_no_pdf_decode_for_editor_listing(client, monkeypatch):
    base = path(paper(client, "Native", ["Plain text"] * 60))
    monkeypatch.setattr(model, "complete", lambda *_: "译文")
    wait(client, start(client, base, all_pages=True))
    monkeypatch.setattr(reading, "open_reader", lambda *_: pytest.fail("unexpected PDF read"))
    response = client.get(base + "/translations?editing=true")
    assert response.is_success and len(response.json()) == 60
    assert not any(row["source_changed"] for row in response.json())


def test_same_ocr_wording_allows_fresh_native_edit_but_rejects_old_revision(client, monkeypatch):
    base = path(paper(client, "Native", ["Same wording"]))
    url = base + "/pages/1"
    assert save(client, url, current(client, url), "Same wording").is_success
    monkeypatch.setattr(model, "complete", lambda *_: "译文")
    wait(client, start(client, base))
    before = read(client, base)
    assert revert(client, url)["ocr"] == 0
    after = read(client, base)
    assert not after["source_changed"] and before["revision"] != after["revision"]
    assert edit(client, base, before).status_code == 409
    assert edit(client, base, after).is_success


def test_ocr_restored_between_paragraph_read_and_model_dispatch(client, monkeypatch):
    base = path(paper(client, "Gap", ["Native wording"]))
    url = base + "/pages/1"
    assert save(client, url, current(client, url), "Old OCR").is_success
    originals = translation_batch.originals
    calls = []

    def changed(doc, page, pdf):
        selected = originals(doc, page, pdf)
        page_edits.save_text(doc, page, "Native wording", 0, None)
        return selected

    monkeypatch.setattr(translation_batch, "originals", changed)
    monkeypatch.setattr(model, "complete", lambda _, text, cfg: calls.append(text) or "迟到稿")
    job = start(client, base, paragraphs=True)
    result = finish(client, job)
    assert result["state"] == "failed" and "原文" in result["message"]
    assert not calls and not drafts()
