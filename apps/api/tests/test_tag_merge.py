"""Tag consolidation across live records, trash, saved queries and reversible paper merges."""

import pytest

from researchflow.store import database

from .test_library import pdf

PATH = "/api/tags/merge"
PREVIEW = PATH + "/preview"
PAIR = {"source_id": 1, "target_id": 2}


def seed_tags(client):
    for i, name in enumerate(("机器学习", "ML", "方法"), start=1):
        payload = {"name": name, "color": f"#12345{i}"}
        assert client.post("/api/tags", json=payload).status_code == 201


def preview(client, pair=PAIR):
    response = client.post(PREVIEW, json=pair)
    assert response.status_code == 200, response.text
    return response.json()


def confirmation(data, pair=PAIR):
    return pair | {"fingerprint": data["fingerprint"], "confirmed": True}


def merge(client, pair=PAIR):
    data = preview(client, pair)
    response = client.post(PATH, json=confirmation(data, pair))
    assert response.status_code == 200, response.text
    assert response.json() == data
    return data


def count(source=1, target=0, overlap=0, trashed=0):
    return {
        "source": source,
        "target": target,
        "overlap": overlap,
        "merged": source + target - overlap,
        "trashed": trashed,
    }


def test_merge_all_reference_types_and_trash(client):
    seed_tags(client)
    for i, tags in enumerate(([1, 2], [1], [2], [3]), start=1):
        payload = {"title": f"合成论文 {i}", "tag_ids": tags}
        assert client.post("/api/papers", json=payload).is_success
    for i, tags in enumerate(([1, 2], [1, 3]), start=1):
        path = f"/api/papers/{i}"
        file = ("example.pdf", pdf(f"第{i}篇"))
        assert client.post(path + "/versions", files={"file": file}).is_success
        note = {"page": 1, "text": "摘录", "tag_ids": tags}
        assert client.post(path + "/annotations", json=note).is_success
        project = {"name": f"项目 {i}", "tag_ids": tags, "archived": i == 1}
        assert client.post("/api/projects", json=project).is_success
    assert client.delete("/api/papers/2").is_success
    assert client.delete("/api/projects/2").is_success
    for kind, tags in [("note", [1, 2]), ("report", [3, 1]), ("note", [2])]:
        doc = {"title": kind, "kind": kind, "tags": tags}
        assert client.post("/api/documents", json=doc).is_success
    for i, filters in enumerate([{"tag": 1}, {"tags": [1, 3]}, {"tags": [2, 1, 3], "tag": 1}]):
        view = {"name": f"视图 {i}", "filters": filters | {"year_from": 2021}}
        assert client.post("/api/papers/collections", json=view).is_success

    data = preview(client)
    assert data["source"]["name"] == "机器学习"
    assert data["target"] == {"id": 2, "name": "ML", "color": "#123452"}
    assert data["counts"] == {
        "papers": count(2, 2, 1, 1),
        "annotations": count(2, 1, 1, 1),
        "projects": count(2, 1, 1, 1),
        "notes": count(1, 2, 1),
        "reports": count(),
        "collections": count(3, 1, 1),
    }
    assert client.get("/api/papers/1").json()["tag_ids"] == [1, 2]
    assert merge(client) == data
    assert sorted(t["id"] for t in client.get("/api/tags").json()) == [2, 3]
    assert client.post("/api/papers/2/restore").json()["tag_ids"] == [2]
    assert client.post("/api/projects/2/restore").json()["tag_ids"] == [2, 3]
    assert client.get("/api/projects/1").json()["tag_ids"] == [2]
    for i, tags in enumerate(([2], [2, 3]), start=1):
        path = f"/api/papers/{i}"
        assert client.get(path).json()["tag_ids"] == [2]
        assert client.get(path + "/annotations").json()[0]["tag_ids"] == tags
    views = [item["filters"] for item in client.get("/api/papers/collections").json()]
    assert all(v["year_from"] == 2021 for v in views)
    assert views[0]["tag"] == 2 and views[0]["tags"] == [3]
    assert views[1]["tags"] == [2, 3]
    assert views[2]["tag"] == 2
    assert client.get("/api/documents/1").json()["tags"] == [2]
    assert client.get("/api/documents/2").json()["tags"] == [3, 2]
    assert client.get("/api/documents/3").json()["version"] == 1
    with database() as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


@pytest.mark.parametrize(
    "native,inherited,expected",
    [([], [1], []), ([1], [2], [2]), ([2], [1], [2]), ([], [1, 2], []), ([1, 3], [1], [2, 3])],
)
def test_tag_merge_respects_later_paper_undo(client, native, inherited, expected):
    seed_tags(client)
    for tags in (native, inherited):
        client.post("/api/papers", json={"title": "同题名论文", "tag_ids": tags})
    payload = {"keep_id": 1, "source_id": 2, "confirmed": True}
    assert client.post("/api/papers/merge", json=payload).is_success
    merge(client)
    assert client.post("/api/papers/2/restore").json()["tag_ids"] == [2]
    assert client.get("/api/papers/1").json()["tag_ids"] == expected


def test_stale_preview_rechecks_identities_not_only_counts(client):
    seed_tags(client)
    for i in [1, 2]:
        client.post("/api/papers", json={"title": str(i), "tag_ids": [i]})
    old = preview(client)
    client.patch("/api/papers/1", json={"tag_ids": [2]})
    client.patch("/api/papers/2", json={"tag_ids": [1]})
    current = preview(client)
    assert current["counts"] == old["counts"] and current["fingerprint"] != old["fingerprint"]
    assert client.post(PATH, json=confirmation(old)).status_code == 409
    client.patch("/api/tags/1", json={"color": "#987654"})
    assert client.post(PATH, json=confirmation(current)).status_code == 409
    recent = preview(client)
    client.delete("/api/papers/2")
    assert client.post(PATH, json=confirmation(recent)).status_code == 409
    recent = preview(client)
    client.delete("/api/tags/2")
    assert client.post(PATH, json=confirmation(recent)).status_code == 409
    assert client.get("/api/papers/2").json()["tag_ids"] == [1]


def test_explicit_confirmation_and_direction(client):
    seed_tags(client)
    body = confirmation(preview(client))
    assert client.post(PATH, json=body | {"confirmed": False}).status_code == 409
    assert client.post(PATH, json=body | {"confirmed": "true"}).status_code == 422
    assert client.post(PATH, json=PAIR).status_code == 422
    assert client.post(PATH, json=body | {"source_id": 2, "target_id": 1}).status_code == 409
    assert client.post(PREVIEW, json=PAIR | {"target_id": 1}).status_code == 422
    assert client.post(PREVIEW, json=PAIR | {"target_id": 4}).status_code == 404
    assert client.post(PREVIEW, json=PAIR | {"source_id": True}).status_code == 422
    assert client.post(PATH, json=body).is_success
    assert client.post(PATH, json=body).status_code == 409


def test_large_merge_counts_across_pages_and_keeps_preview_compact(client):
    seed_tags(client)
    with database() as db:
        db.executemany(
            "INSERT INTO papers(title,authors,status) VALUES(?,'[]','unread')",
            ((f"合成文献 {i}",) for i in range(10000)),
        )
        db.execute("INSERT INTO paper_tags SELECT id,1 FROM papers WHERE id%4!=0")
        db.execute("INSERT INTO paper_tags SELECT id,2 FROM papers WHERE id%2=0")
    review = client.post(PREVIEW, json=PAIR)
    assert len(review.content) < 2000
    assert review.json()["counts"]["papers"] == count(7500, 5000, 2500)
    result = client.post(PATH, json=confirmation(review.json()))
    assert result.is_success and result.json() == review.json()
    with database() as db:
        assert db.execute("SELECT count(*) FROM paper_tags WHERE tag_id=2").fetchone()[0] == 10000
        assert not db.execute("SELECT 1 FROM paper_tags WHERE tag_id=1").fetchone()
        assert not db.execute("PRAGMA foreign_key_check").fetchall()
