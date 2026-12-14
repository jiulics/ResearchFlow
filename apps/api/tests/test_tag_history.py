"""Mapped tag IDs on new revisions never alter the original document or its other sources."""

import pytest

from researchflow.store import database

from .test_tag_merge import PATH, confirmation, merge, preview, seed_tags

HISTORY = "/api/documents/1/versions"
FIRST = HISTORY + "/1"


def seed_note(client):
    seed_tags(client)
    client.post("/api/papers", json={"title": "初稿题名", "tag_ids": [1]})
    note = {"kind": "note", "title": "概览", "body": "原始正文", "tags": [1, 2], "papers": [1]}
    assert client.post("/api/documents", json=note).is_success
    return note


def restore(client, expected):
    response = client.post(FIRST + "/restore", json={"expected_version": expected})
    assert response.is_success, response.text
    return response.json()


def test_redirect_history_and_deleted_names(client):
    note = seed_note(client)
    initial = client.get(FIRST).json()
    export = client.get(FIRST + "/export?format=json").content
    client.patch("/api/papers/1", json={"title": "现在的题名"})
    merge(client)
    assert client.put("/api/documents/1", json=note | {"version": 1}).status_code == 409
    merge(client, {"source_id": 2, "target_id": 3})
    now = client.get("/api/documents/1").json()
    assert now["tags"] == [3] and now["version"] == 3
    assert restore(client, 3)["tags"] == [3]
    restored = client.get(HISTORY + "/4").json()
    assert restored["source_version"] == 1
    assert restored["sources"]["tags"] == [{"id": 3, "name": "方法"}]
    assert restored["sources"]["papers"] == initial["sources"]["papers"]
    assert restored["document"] == initial["document"] | {"tags": [3]}

    assert client.delete("/api/tags/3").is_success
    for name in ["机器学习", "ML", "方法"]:
        assert client.post("/api/tags", json={"name": name}).json()["id"] > 3
    assert restore(client, 4)["tags"] == []
    assert client.get(HISTORY + "/5").json()["sources"]["tags"] == []
    assert client.get(FIRST).json() == initial
    assert client.get(FIRST + "/export?format=json").content == export
    assert client.post("/api/documents", json=note).json()["tags"] == []


def test_unversioned_draft_gets_both_snapshots(client):
    seed_tags(client)
    with database() as db:
        db.execute("""INSERT INTO documents(kind,title,body,tags)
            VALUES ('report','研究笔记','记录','[1,3,1]')""")
    assert preview(client)["counts"]["reports"]["source"] == 1
    with database() as db:
        assert db.execute("SELECT count(*) FROM document_versions").fetchone()[0] == 0
    merge(client)
    assert client.get(FIRST).json()["document"]["tags"] == [1, 3, 1]
    assert client.get(HISTORY + "/2").json()["document"]["tags"] == [2, 3]


def test_incoming_redirect_invalidates_review_without_live_documents(client):
    seed_tags(client)
    pair = {"source_id": 2, "target_id": 3}
    reviewed = preview(client, pair)
    merge(client)
    assert preview(client, pair)["counts"] == reviewed["counts"]
    assert client.post(PATH, json=confirmation(reviewed, pair)).status_code == 409
    merge(client, pair)


def test_transaction_rolls_back_corrupt_history(client):
    seed_note(client)
    view = {"name": "一组文献", "filters": {"tag": 1}}
    assert client.post("/api/papers/collections", json=view).is_success
    with database() as db:
        db.execute("UPDATE document_versions SET snapshot='{}'")
    data = preview(client)
    assert client.post(PATH, json=confirmation(data)).status_code == 409
    assert preview(client) == data
    assert client.get("/api/papers/1").json()["tag_ids"] == [1]
    assert client.get("/api/papers/collections").json()[0]["filters"]["tag"] == 1
    with database() as db:
        assert db.execute("SELECT count(*) FROM tag_redirects").fetchone()[0] == 0


@pytest.mark.parametrize("kind", ["collection", "document"])
def test_stale_saved_query_or_draft_requires_new_review(client, kind):
    note = seed_note(client)
    data = preview(client)
    if kind == "collection":
        client.post("/api/papers/collections", json={"name": "视图", "filters": {"tags": [1, 2]}})
    else:
        client.put("/api/documents/1", json=note | {"version": 1, "body": "新说明"})
    assert client.post(PATH, json=confirmation(data)).status_code == 409
    merge(client)
