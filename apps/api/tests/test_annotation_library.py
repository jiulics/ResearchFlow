"""Cross-paper annotation browsing, shared labels, ownership and snapshot links."""

from researchflow.store import database

from .test_backup_import import PREVIEW, RESTORE, confirmation, export, upload
from .test_library import pdf


def reference(client, title):
    data = client.post("/api/papers", json={"title": title}).json()
    return revision(client, data["id"], title)


def revision(client, paper, name):
    files = {"file": (name + ".pdf", pdf(name))}
    return client.post(f"/api/papers/{paper}/versions", files=files).json()["version_id"]


def mark(client, paper, **payload):
    response = client.post(f"/api/papers/{paper}/annotations", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def tag(client):
    payload = {"name": "方法待核", "color": "#a71361"}
    return client.post("/api/tags", json=payload).json()["id"]


def search(client, **query):
    response = client.get("/api/annotations", params=query)
    assert response.status_code == 200, response.text
    return response.json()


def test_search_all_versions_and_literal_keywords(client):
    first = reference(client, "云图对照")
    reference(client, "另一项研究")
    label = tag(client)
    item = mark(client, 1, quote="Fold A 95%", text="复核", tag_ids=[label, label])
    assert item["tag_ids"] == [label]
    current = revision(client, 1, "修订版")
    mark(client, 1, kind="note", text="新版本")
    mark(client, 2, quote="Fold B", text="复核")
    assert search(client)["paper_count"] == 2
    assert search(client, q="fold 复核")["total"] == 2
    (row,) = search(client, q="ＦＯＬＤ 95% 方法待核 云图")["items"]
    assert row["version_id"] == first and row["current_version_id"] == current
    assert row["reader_id"] == row["paper_id"] == 1
    assert row["tag_ids"] == [label]
    assert search(client, untagged=True)["total"] == 2
    assert search(client, kind="note", paper_id=1)["total"] == 1
    assert search(client, tag_id=label)["total"] == 1
    assert client.get("/api/papers/1").json()["tag_ids"] == []
    client.post("/api/projects", json={"name": "合成研究", "paper_ids": [1]})
    assert search(client, project_id=1)["total"] == 2
    assert client.patch("/api/annotations/1", json={"tag_ids": [99]}).status_code == 422
    assert search(client, tag_id=label)["total"] == 1
    assert client.patch("/api/annotations/1", json={"tag_ids": []}).json()["tag_ids"] == []


def test_atomic_batch_and_trash(client):
    label = tag(client)
    for index in (1, 2):
        reference(client, f"文献 {index}")
        mark(client, index, page=2, quote="Original")
    body = {"tag_id": label, "annotation_ids": [1, 2, 1], "mode": "add"}
    endpoint = "/api/annotations/batch-tags"
    client.delete("/api/papers/2")
    assert search(client)["total"] == 1
    assert client.post(endpoint, json=body).status_code == 409
    assert search(client, tag_id=label)["items"] == []
    client.post("/api/papers/2/restore")
    assert client.post(endpoint, json=body).json() == {"changed": 2}
    assert client.post(endpoint, json=body).json() == {"changed": 0}
    assert client.get("/api/papers/2/annotations").json()[0]["tag_ids"] == [label]
    assert client.post(endpoint, json=body | {"mode": "remove"}).json() == {"changed": 2}
    assert client.post(endpoint, json=body).is_success
    client.delete(f"/api/tags/{label}")
    assert search(client, untagged=True)["total"] == 2


def test_reversible_merge_uses_active_reader_but_keeps_owner(client):
    main = reference(client, "分析实验数据")
    version = reference(client, "分析 实验 数据。")
    mark(client, 2, page=2, text="原始结论")
    merge = {"keep_id": 1, "source_id": 2, "confirmed": True}
    assert client.post("/api/papers/merge", json=merge).is_success
    (row,) = search(client)["items"]
    assert (row["paper_id"], row["reader_id"], row["version_id"]) == (2, 1, version)
    assert (
        client.get(f"/api/papers/1/annotations?version_id={version}").json()[0]["id"] == row["id"]
    )
    note = client.post("/api/annotations/1/copy", json={"version_id": main, "page": 1}).json()
    assert note["origin"]["paper_id"] == 1
    client.post("/api/papers/2/restore")
    assert search(client, paper_id=2)["items"][0]["reader_id"] == 2
    assert client.get("/api/annotations/2/origin").json()["paper_id"] == 2
    client.delete("/api/papers/2")
    assert search(client)["items"][0]["origin"] is None
    assert client.get("/api/annotations/2/origin").status_code == 404
    client.post("/api/papers/2/restore")
    assert search(client, paper_id=1)["items"][0]["origin"]["paper_id"] == 2


def test_copy_chain_preserves_first_version_after_source_edit_and_removal(client):
    v1 = reference(client, "历史稿")
    label = tag(client)
    rects = [[0.12, 0.21, 0.24, 0.03]]
    original = mark(client, 1, page=2, rects=rects, quote="Evidence", text="核对", tag_ids=[label])
    v2 = revision(client, 1, "修订稿")
    endpoint = "/api/annotations/1/copy"
    assert client.post(endpoint, json={"version_id": v1, "page": 1}).status_code == 409
    assert client.post(endpoint, json={"version_id": v2, "page": 8}).status_code == 422
    other = reference(client, "其他研究")
    assert client.post(endpoint, json={"version_id": other, "page": 1}).status_code == 404
    copy = client.post(endpoint, json={"version_id": v2, "page": 1}).json()
    assert copy["kind"] == "note" and copy["rects"] == []
    assert (copy["quote"], copy["text"], copy["tag_ids"]) == ("Evidence", "核对", [label])
    assert copy["origin"] == {"paper_id": 1, "version_id": v1, "page": 2}
    v3 = revision(client, 1, "终稿")
    second = client.post("/api/annotations/2/copy", json={"version_id": v3, "page": 1}).json()
    assert second["origin"] == copy["origin"]
    assert client.patch(
        "/api/annotations/1", json={"page": 1, "rects": [], "tag_ids": []}
    ).is_success
    origin = client.get("/api/annotations/3/origin").json()
    assert origin["source_id"] == original["id"] and origin["page"] == 2
    assert origin["rects"] == rects and origin["version_id"] == v1
    client.delete("/api/annotations/1")
    client.delete("/api/annotations/2")
    origin = client.get("/api/annotations/3/origin").json()
    assert origin["source_id"] is None and origin["rects"] == rects
    assert search(client)["items"][0]["tag_ids"] == [label]
    client.delete("/api/papers/1")
    assert client.get("/api/annotations/3/origin").status_code == 404
    client.delete("/api/papers/1?permanent=true")
    with database() as db:
        assert not db.execute("SELECT * FROM annotation_origins").fetchall()
        assert not db.execute("SELECT * FROM annotation_tags").fetchall()


def test_archive_pagination_after_filtering(client):
    client.post("/api/papers", json={"title": "无文件的书目"})
    for n in range(32):
        mark(client, 1, text=f"术语 {n}")
    page = search(client, page=2)
    assert page["page"] == 2 and page["total"] == 32
    assert [row["id"] for row in page["items"]] == [2, 1]
    first = search(client, page=2, q="术语 31")
    assert first["page"] == 1 and first["items"][0]["version_id"] is None
    assert (
        client.post("/api/annotations/1/copy", json={"version_id": 1, "page": 1}).status_code == 409
    )


def test_annotation_history_and_labels_survive_portable_backup(client, tmp_path, monkeypatch):
    first = reference(client, "合成稿 A")
    label = tag(client)
    mark(client, 1, quote="Evidence", page=2, rects=[[0.1, 0.3, 0.4, 0.15]], tag_ids=[label])
    second = revision(client, 1, "合成稿 B")
    copy = client.post("/api/annotations/1/copy", json={"version_id": second, "page": 1})
    assert copy.status_code == 201
    expected = client.get("/api/annotations/2/origin").json()
    assert expected["version_id"] == first
    files = upload(export(client))
    monkeypatch.setenv("RESEARCHFLOW_DB", str(tmp_path / "reader-restored.sqlite3"))
    preview = client.post(PREVIEW, files=files)
    assert preview.is_success, preview.text
    result = client.post(RESTORE, files=files, data=confirmation(preview.json()))
    assert result.is_success, result.text
    assert search(client, tag_id=label)["total"] == 2
    assert client.get("/api/annotations/2/origin").json() == expected
