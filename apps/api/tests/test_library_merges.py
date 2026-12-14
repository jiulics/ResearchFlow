"""Approval, source resolution, foreign keys and undo across related workspaces."""

from researchflow.store import database

from .helpers import upload
from .test_library import pdf

MERGE = {"keep_id": 1, "source_id": 2, "confirmed": True}
PATH = "/api/papers/merge"


def test_duplicates_require_review(client):
    for title, doi in [("A Study of Sample Data", "10.1/a"), ("A Study of Sample Datas", "10.1/b")]:
        client.post("/api/papers", json={"title": title, "doi": doi})
    assert client.get("/api/papers/duplicates").json() == []
    assert client.post(PATH, json=MERGE).status_code == 409
    client.patch("/api/papers/2", json={"doi": ""})
    pair = client.get("/api/papers/duplicates").json()[0]
    assert pair["score"] >= 0.88 and (pair["first"], pair["second"]) == (2, 1)
    assert client.post(PATH, json=MERGE | {"confirmed": False}).status_code == 409
    assert client.post(PATH, json=MERGE | {"confirmed": "true"}).status_code == 422
    assert client.post(PATH, json=MERGE | {"keep_id": 2}).status_code == 409
    assert len(client.get("/api/papers").json()) == 2


def test_merge_keeps_original_urls_links_and_new_notes(client):
    upload(client, b"epoch,metric\n1,1")
    for path in ["projects", "tags", "folders"]:
        client.post("/api/" + path, json={"name": "合成分类"})
    client.post("/api/papers", json={"title": "分析实验数据", "notes": "笔记一"})
    links = {"project_ids": [1], "tag_ids": [1], "folder_ids": [1], "run_ids": [1]}
    client.post(
        "/api/papers",
        json=links
        | {
            "title": "分析 实验 数据。",
            "notes": "笔记二",
            "doi": "10.3/b",
            "authors": ["第二位"],
            "favorite": True,
        },
    )
    client.post("/api/documents", json={"title": "笔记", "kind": "note", "papers": [2]})
    first, second = pdf("第一版"), pdf("第二版")
    client.post("/api/papers/1/versions", files={"file": ("first.pdf", first)})
    client.post("/api/papers/2/versions", files={"file": ("second.pdf", second)})
    client.post("/api/papers/2/annotations", json={"page": 2, "text": "合并前"})
    for i in [1, 2]:
        client.post(f"/api/papers/{i}/attachments", files={"file": ("file.txt", b"same")})
    merged = client.post(PATH, json=MERGE).json()
    assert merged["merged_from"] == 2
    assert merged["notes"] == "笔记一\n\n笔记二"
    assert merged["authors"] == ["第二位"]
    assert merged["favorite"] and len(merged["attachments"]) == len(merged["versions"]) == 2
    assert all(merged[k] == v for k, v in links.items())
    assert client.get("/api/documents/1").json()["papers"] == [1]
    assert client.get("/api/projects/1").json()["paper_ids"] == [1]
    assert client.get("/api/papers/1/pdf").content == first
    assert client.get("/api/papers/2/pdf").content == second
    assert client.get("/api/papers/1/pdf?version_id=2").content == second
    assert client.post("/api/papers/import", files={"file": ("v.pdf", second)}).json()["id"] == 1
    assert client.get("/api/papers/1/annotations?version_id=2").json()[0]["text"] == "合并前"
    assert client.get("/api/papers?trash=true").json()[0]["merged_into"] == 1
    assert client.delete("/api/papers/2?permanent=true").status_code == 409
    assert client.delete("/api/papers/1").status_code == 409
    edit = {"version_id": 2, "page": 2, "notes": "新笔记"}
    assert client.patch("/api/papers/1", json=edit).status_code == 200
    client.post("/api/papers/1/annotations", json={"page": 2, "text": "合并后"})
    source = client.post("/api/papers/2/restore").json()
    assert source["notes"] == "笔记二" and source["page"] == 2
    assert all(source[k] == v for k, v in links.items())
    assert client.get("/api/documents/1").json()["papers"] == [2]
    assert client.get("/api/projects/1").json()["paper_ids"] == [2]
    assert len(client.get("/api/papers/2/annotations").json()) == 2
    assert client.get("/api/papers/1/pdf?version_id=2").status_code == 404
    main = client.get("/api/papers/1").json()
    assert main["notes"] == "新笔记" and main["doi"] == ""
    assert not main["favorite"] and not main["project_ids"]
    assert len(main["attachments"]) == len(main["versions"]) == 1
    with database() as db:
        assert not db.execute("PRAGMA foreign_key_check").fetchall()


def test_empty_primary_inherits_pdf_temporarily(client):
    client.post("/api/papers", json={"title": "测试"})
    data = pdf("测试")
    client.post("/api/papers/import", files={"file": ("source.pdf", data)})
    assert client.post(PATH, json=MERGE).json()["version_id"] == 1
    assert client.get("/api/papers/1/pdf").content == data
    assert client.post("/api/papers/2/restore").status_code == 200
    assert client.get("/api/papers/1").json()["version_id"] is None
    assert client.get("/api/papers/2/pdf").content == data
