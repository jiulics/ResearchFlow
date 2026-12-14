"""Search public reading results without preparing PDF caches or contacting a provider."""

from hashlib import sha256

import pytest

from researchflow.services import model, reading
from researchflow.store import database

from .test_fulltext import CACHE, SEARCH, ocr, paper, post, version
from .test_ocr_editing import path
from .test_translation import wait
from .test_translation_revisions import edit, read
from .test_translation_writeback import start


def translated(client, q="", **options):
    return post(client, SEARCH, source="translation", q=q, **options)


def coverage(papers, pages, cached=0, stale=0):
    return dict(papers=papers, pages=pages, cached=cached, empty=0, stale=stale)


def save(doc, source, translation, language="中文", page=1, key="draft", date="2026-01-01"):
    with database() as db:
        db.execute(
            "INSERT INTO translations VALUES(?,?,?,?,?,?,?)",
            (doc["sha256"], page, key, language, source, translation, date),
        )


def blocked(*_args, **_kwargs):
    pytest.fail("Unexpected model call, PDF read or cache preparation")


def test_paragraph_search_and_manual_correction_without_source_cache(client, monkeypatch):
    doc = paper(client, "Paper", ["Source wording"])
    base = path(doc)
    monkeypatch.setattr(model, "complete", lambda *_: "第一稿")
    wait(client, start(client, base, paragraphs=True))
    assert translated(client, "第一稿")["total"] == 1
    corrected = "  本  地\n研 究 Ａ\u00adbc [1] 和 ABC [1]。  "
    assert edit(client, base, read(client, base), corrected).is_success
    monkeypatch.setattr(model, "complete", blocked)
    monkeypatch.setattr(model, "config", blocked)
    monkeypatch.setattr(reading, "open_reader", blocked)
    monkeypatch.setattr(reading, "extract_text", blocked)
    assert translated(client, "第一稿")["total"] == translated(client, ".*")["total"] == 0
    hit = translated(client, " 研 究 abc   [1] ")
    assert hit["coverage"] == coverage(1, 1, 1) and hit["total"] == 1
    assert hit["items"] == [
        {
            "paper_id": doc["id"],
            "version_id": doc["version_id"],
            "title": "Paper",
            "page": 1,
            "ocr": False,
            "before": "本地",
            "match": "研究 Abc [1]",
            "after": " 和 ABC [1]。",
            "language": "中文",
            "translation_hash": sha256(corrected.encode("utf-8")).hexdigest(),
        }
    ]
    assert translated(client, "  \u00ad ") == {
        "coverage": coverage(1, 1, 1),
        "items": [],
        "page": 1,
        "page_size": 20,
        "total": 0,
    }
    original = post(client, SEARCH, q="研究")
    assert original == post(client, SEARCH, q="研究", source="original", language="日文")
    assert original["total"] == 0 and original["coverage"]["cached"] == 0
    with database() as db:
        assert not db.execute("SELECT 1 FROM paper_text").fetchone()


def test_latest_per_language_and_stale_never_falls_back(client, monkeypatch):
    doc = paper(client, "History", ["Native", "Other", "Third"])
    ocr(client, doc, 1, "current source")
    ocr(client, doc, 2, "first\n\n  second")
    save(doc, "current source", "older active hit", key="earlier")
    save(doc, "stale source", "stale hit", key="later")
    save(doc, "first\n\nsecond", "current hit", page=2)
    save(doc, "Third", "replaced hit", page=3, key="earlier")
    save(doc, "Third", "   \n", page=3)
    save(doc, "bad", "outside hit", page=4)
    save(doc, "current source", "German HIT", language="德文")
    save(doc, "stale source", "earlier date", language="德文", key="early", date="2000")
    monkeypatch.setattr(reading, "open_reader", blocked)
    result = translated(client, "hit")
    assert result["coverage"] == coverage(1, 3, 1, 1)
    assert result["total"] == 1
    assert result["items"][0]["page"] == 2 and result["items"][0]["ocr"]
    de = translated(client, "hit", language="德文")
    assert de["coverage"] == coverage(1, 3, 1)
    assert de["items"][0]["match"] == "HIT" and de["items"][0]["language"] == "德文"
    for language in ["英文", "日文", "法文"]:
        assert translated(client, "hit", language=language)["coverage"] == coverage(1, 3)
    ocr(client, doc, 2, "retyped")
    assert translated(client, "hit")["coverage"] == coverage(1, 3, 0, 2)
    assert translated(client, "hit")["items"] == []


def test_projects_version_switch_trash_and_merged_reader_identity(client):
    client.post("/api/projects", json={"name": "Selected"})
    doc = paper(client, "Paper", ["First"], project_ids=[1])
    save(doc, "First", "old hit")
    latest = version(client, doc["id"], "New", ["Current", "Other"])
    save(latest, "Current", "new hit")
    other = paper(client, "Different", ["Outside"])
    save(other, "Outside", "outside hit")
    filters = {"project": 1}
    assert translated(client, "old")["total"] == 0
    assert translated(client, "hit")["total"] == 2
    result = translated(client, "hit", filters=filters)
    assert result["coverage"] == coverage(1, 2, 1)
    assert result["items"][0]["version_id"] == latest["version_id"]
    assert client.patch("/api/papers/1", json={"version_id": doc["version_id"]}).is_success
    assert translated(client, "new hit")["total"] == 0
    assert translated(client, "old hit", filters=filters)["total"] == 1
    assert client.delete("/api/papers/1").is_success
    assert translated(client, "hit", filters=filters)["coverage"] == coverage(0, 0)
    holder = client.post("/api/papers", json={"title": "Different", "project_ids": [1]}).json()
    merge = {"keep_id": holder["id"], "source_id": other["id"], "confirmed": True}
    assert client.post("/api/papers/merge", json=merge).is_success
    borrowed = translated(client, "hit", filters=filters)["items"][0]
    assert borrowed["paper_id"] == holder["id"]
    assert borrowed["version_id"] == other["version_id"]
    assert client.post("/api/papers/2/restore").is_success
    assert translated(client, "hit", filters=filters)["total"] == 0
    assert translated(client, "hit")["items"][0]["paper_id"] == other["id"]


@pytest.mark.parametrize(
    "field,value",
    [("source", "both"), ("source", None), ("language", "English"), ("language", None)],
)
def test_invalid_selection(client, field, value):
    assert client.post(SEARCH, json={field: value}).status_code == 422
    assert client.post(CACHE, json={field: value}).status_code == 422
