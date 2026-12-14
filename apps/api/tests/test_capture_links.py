"""Native status and optional public PDF links. Only synthetic data enters temporary workspaces."""

import json

import pytest

from researchflow.store import database as connect

from .test_capture import ENDPOINT, ORIGIN, native


def queue(database, name, data):
    directory = database.parent / "inbox"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")


def test_status_round_trip_does_not_create_an_inbox(database, tmp_path):
    assert native(tmp_path, {"action": "status"}) == {
        "ok": True,
        "status": "ready",
        "pdf_links": True,
    }
    assert not native(tmp_path, {"action": "status"}, ORIGIN.replace("a" * 32, "c" * 32))["ok"]
    assert not (database.parent / "inbox").exists()


def test_capture_links_persist_separately_and_survive_duplicates(client, database, tmp_path):
    page = "https://journal.example.org/paper/1"
    pdf = "https://journal.example.org/article/1.pdf"
    message = {
        "title": "合成文献",
        "url": page,
        "doi": "10.5555/abc",
        "pdf_url": pdf + "?utm_source=discard#p",
    }
    assert native(tmp_path, message)["ok"]
    (entry,) = (database.parent / "inbox").glob("*.json")
    assert json.loads(entry.read_text("utf8"))["pdf_url"] == pdf
    assert client.post(ENDPOINT).json() == {"count": 1, "failed": 0}
    item = client.get("/api/papers/1").json()
    assert item["url"] == page and item["pdf_urls"] == [pdf]
    assert item["versions"] == [] and item["notes"] == ""
    assert client.patch("/api/papers/1", json={"notes": "用户原有笔记"}).is_success
    queue(database, "duplicate", message)
    another = "https://arxiv.org/pdf/2401.12345v2"
    queue(database, "other", message | {"url": "https://other.example.org/", "pdf_url": another})
    assert client.post(ENDPOINT).json() == {"count": 0, "failed": 0}
    item = client.get("/api/papers/1").json()
    assert item["url"] == page and item["notes"] == "用户原有笔记"
    assert sorted(item["pdf_urls"]) == sorted([pdf, another])
    (row,) = client.post("/api/papers/search", json={}).json()["items"]
    assert row["pdf_urls"] == item["pdf_urls"]
    assert client.delete("/api/papers/1").is_success
    assert client.delete("/api/papers/1?permanent=true").is_success
    with connect() as db:
        assert not db.execute("SELECT * FROM paper_pdf_links").fetchall()


def test_explicit_link_after_url_only_capture_and_reversible_merge(client, database):
    first = {"title": "Synthetic experiment data", "url": "https://example.org/p/1"}
    second = {"title": "Synthetic experiment data.", "url": "https://example.org/p/2"}
    pdf = "https://example.org/view/article/2"
    queue(database, "1", first)
    queue(database, "2", second)
    assert client.post(ENDPOINT).json() == {"count": 2, "failed": 0}
    assert client.get("/api/papers/2").json()["pdf_urls"] == []
    queue(database, "3", second | {"pdf_url": pdf})
    assert client.post(ENDPOINT).json() == {"count": 0, "failed": 0}
    merge = {"keep_id": 1, "source_id": 2, "confirmed": True}
    assert client.post("/api/papers/merge", json=merge).json()["pdf_urls"] == [pdf]
    queue(database, "4", second | {"pdf_url": pdf})
    assert client.post(ENDPOINT).json() == {"count": 0, "failed": 0}
    assert client.post("/api/papers/2/restore").json()["pdf_urls"] == [pdf]
    assert client.delete("/api/papers/2").is_success
    queue(database, "5", second | {"pdf_url": pdf})
    assert client.post(ENDPOINT).json() == {"count": 0, "failed": 1}
    assert client.post("/api/papers/2/restore").is_success
    assert client.post(ENDPOINT).json() == {"count": 0, "failed": 0}
    assert client.get("/api/papers/1").json()["pdf_urls"] == []


@pytest.mark.parametrize(
    "url",
    [
        "file:///notes/example.pdf",
        "https://name:password@journal.example.org/demo.pdf",
        "https://192.168.12.5/notes.pdf",
        "http://localhost/private.pdf",
        "https://site.local/record.pdf",
        "javascript:alert(1)",
        "http://[::1]/local.pdf",
        "https://0x7f000001/hidden.pdf",
    ],
)
def test_local_or_non_web_links_are_never_exposed_as_public_pdf(client, database, url):
    queue(database, "local", {"title": "Synthetic", "url": "https://example.org/p", "pdf_url": url})
    assert client.post(ENDPOINT).json() == {"count": 1, "failed": 0}
    assert client.get("/api/papers/1").json()["pdf_urls"] == []


def test_link_preserves_public_article_keys_and_skips_signed_metadata(client, database, tmp_path):
    page = "https://journal.example.org/article?arnumber=20151"
    pdf = "https://journal.example.org/stamp/stamp.jsp?arnumber=20151&format=pdf"
    message = {"title": "编号论文", "url": page, "doi": "10.5555/pub-test"}
    assert native(tmp_path, message | {"pdf_url": pdf + "&utm_source=ref#page=3"})["ok"]
    assert native(tmp_path, {"metadata": message | {"pdf_url": pdf + "&token=private"}})["ok"]
    records = [item.read_text("utf8") for item in (database.parent / "inbox").glob("*.json")]
    assert len(records) == 2 and all("private" not in record for record in records)
    assert client.post(ENDPOINT).json() == {"count": 1, "failed": 0}
    item = client.get("/api/papers/1").json()
    assert item["url"] == page and item["pdf_urls"] == [pdf]
