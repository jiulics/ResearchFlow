"""Run model callbacks behind a gate so another request always wins the targeted race."""

from threading import Event
from time import monotonic, sleep

import pytest

from researchflow.services import model
from researchflow.store import database

from .test_library import pdf
from .test_translation import paper, wait
from .test_translation_revisions import edit, read


def start(client, base, **options):
    result = client.post(base + "/translate", json={"page": 1} | options)
    assert result.is_success, result.text
    return result.json()["id"]


def delayed(client, monkeypatch, base, during, **options):
    started, release = Event(), Event()

    def provider(*_):
        started.set()
        assert release.wait(10)
        return "迟到的机器译文"

    monkeypatch.setattr(model, "complete", provider)
    key = start(client, base, **options)
    try:
        assert started.wait(5)
        during()
    finally:
        release.set()
        completed = finish(client, key)
    return completed


def finish(client, key):
    deadline = monotonic() + 5
    while monotonic() < deadline:
        result = client.get("/api/work/" + key).json()
        if result["state"] in ("failed", "done", "cancelled"):
            return result
        sleep(0.01)
    pytest.fail("translation job did not settle")


@pytest.fixture
def initial(client, monkeypatch):
    base = paper(client)
    monkeypatch.setattr(model, "complete", lambda *_: "初始译文")
    wait(client, start(client, base))
    return base


@pytest.mark.parametrize("paragraphs", [False, True])
def test_late_refresh_cannot_supersede_human_revision(client, monkeypatch, initial, paragraphs):
    before = read(client, initial)

    def correct():
        assert edit(client, initial, before, "核对后保存的人工稿").is_success

    outcome = delayed(client, monkeypatch, initial, correct, refresh=True, paragraphs=paragraphs)
    assert read(client, initial)["translated"] == "核对后保存的人工稿"
    assert (
        outcome["state"] == "failed"
        and "译文" in outcome["message"]
        and "第 1 页" in outcome["message"]
    )
    assert outcome["current"] == 0
    with database() as db:
        assert db.execute("SELECT count(*) FROM translations").fetchone()[0] == 1


@pytest.mark.parametrize("paragraphs", [False, True])
def test_ocr_replaced_while_provider_busy(client, monkeypatch, paragraphs):
    base = paper(client)
    assert client.put(base + "/pages/1", json={"body": "Old OCR\n\n Body"}).is_success

    def replace():
        assert client.put(base + "/pages/1", json={"body": "Corrected OCR"}).is_success

    outcome = delayed(client, monkeypatch, base, replace, paragraphs=paragraphs)
    assert client.get(base + "/translations").json() == []
    assert outcome["state"] == "failed" and "原文" in outcome["message"]
    wait(client, start(client, base, paragraphs=paragraphs))
    assert read(client, base)["original"] == "Corrected OCR"


@pytest.mark.parametrize("permanent", [False, True])
def test_removed_pdf_cannot_receive_late_translation(client, monkeypatch, permanent):
    base = paper(client)

    def remove():
        assert client.delete("/api/papers/1").is_success
        if permanent:
            assert client.delete("/api/papers/1?permanent=true").is_success

    outcome = delayed(client, monkeypatch, base, remove)
    with database() as db:
        assert not db.execute("SELECT 1 FROM translations").fetchone()
    assert outcome["state"] == "failed" and "PDF" in outcome["message"]


def test_resume_preserves_earlier_pages_and_retries_conflicting_page(client, monkeypatch, initial):
    assert edit(client, initial, read(client, initial), "第一页已校订").is_success

    def replace():
        assert client.put(initial + "/pages/2", json={"body": "Corrected second"}).is_success

    outcome = delayed(client, monkeypatch, initial, replace, all_pages=True)
    assert outcome["state"] == "failed" and "第 2 页" in outcome["message"]
    assert outcome["current"] == 1
    calls = []

    def provider(system, text, cfg):
        calls.append(text)
        return "续译第二页"

    monkeypatch.setattr(model, "complete", provider)
    wait(client, start(client, initial, all_pages=True))
    result = client.get(initial + "/translations").json()
    assert [row["translated"] for row in result] == ["第一页已校订", "续译第二页"]
    assert calls == ["Corrected second"]


def test_independent_language_page_and_historical_pdf_remain_editable(client, monkeypatch, initial):
    wait(client, start(client, initial, language="英文"))
    other = read(client, initial, language="英文")
    files = {"file": ("v2.pdf", pdf("V2"))}
    assert client.post("/api/papers/1/versions", files=files).is_success

    def unrelated():
        assert edit(client, initial, other, "Revised English").is_success
        assert client.put(initial + "/pages/2", json={"body": "Other page"}).is_success

    outcome = delayed(client, monkeypatch, initial, unrelated, refresh=True)
    assert outcome["state"] == "done"
    assert read(client, initial)["translated"] == "迟到的机器译文"
    assert read(client, initial, language="英文")["translated"] == "Revised English"


def test_same_page_newer_job_finishes_first(client, monkeypatch):
    base = paper(client)

    def newer():
        monkeypatch.setattr(model, "complete", lambda *_: "另一窗口先完成")
        wait(client, start(client, base))

    outcome = delayed(client, monkeypatch, base, newer)
    assert outcome["state"] == "failed" and "译文" in outcome["message"]
    assert read(client, base)["translated"] == "另一窗口先完成"


def test_hidden_target_changes_without_changing_visible_record(client, monkeypatch, initial):
    original = read(client, initial)
    wait(client, start(client, initial, paragraphs=True))

    def tie():
        with database() as db:
            db.execute("UPDATE translations SET updated_at='2026-01-01 00:00:00'")

    tie()
    visible = read(client, initial)
    assert visible["fingerprint"] != original["fingerprint"]

    def older_client():
        payload = {"fingerprint": original["fingerprint"], "translated": "兼容客户端人工稿"}
        assert client.put(initial + "/translations/1", json=payload).is_success
        tie()
        assert read(client, initial) == visible

    outcome = delayed(client, monkeypatch, initial, older_client, refresh=True)
    assert outcome["state"] == "failed" and "译文" in outcome["message"]
    with database() as db:
        row = db.execute(
            "SELECT translated FROM translations WHERE fingerprint=?", (original["fingerprint"],)
        ).fetchone()
        assert row[0] == "兼容客户端人工稿"
