"""Library organization with a temporary, synthetic 1,200-reference catalogue."""

from researchflow.library.listing import list_papers
from researchflow.store import database


def test_collections_and_batch_labels(client):
    client.post("/api/tags", json={"name": "数学"})
    for i in range(3):
        client.post("/api/papers", json={"title": f"函数 {i}"})
    path = "/api/papers/collections"
    view = {
        "name": "近期待读",
        "filters": {"view": "unread", "search": "函数", "order": "year", "tag": 1},
    }
    item = client.post(path, json=view)
    assert item.status_code == 201
    assert client.post(path, json=view).status_code == 409
    assert client.get(path).json() == [view | {"id": 1}]
    assert client.post(path, json={"name": "错误", "filters": {"tag": 2}}).status_code == 404
    assert client.post(path, json={"name": "错误", "filters": {"view": "trash"}}).status_code == 422
    change = {"mode": "add", "tag_id": 1, "paper_ids": [1, 1, 2]}
    batch = "/api/papers/batch-tags"
    assert client.post(batch, json=change).json() == {"changed": 2}
    assert client.post(batch, json=change).json() == {"changed": 0}
    assert len(client.get("/api/papers?tag_id=1").json()) == 2
    client.delete("/api/papers/3")
    assert (
        client.post(batch, json=change | {"mode": "remove", "paper_ids": [1, 3]}).status_code == 409
    )
    assert len(client.get("/api/papers?tag_id=1").json()) == 2
    assert client.post(batch, json=change | {"mode": "remove"}).json() == {"changed": 2}
    assert client.get("/api/papers?tag_id=1").json() == []
    assert client.delete(path + "/1").status_code == 204
    assert len(client.get("/api/papers").json()) == 2


def test_thousand_references_use_batched_list_queries(client):
    client.post("/api/tags", json={"name": "合成"})
    with database() as db:
        db.executemany(
            """INSERT INTO papers(title,authors,year,status,favorite)
                        VALUES(?,'["Synth"]',2026,'unread',?)""",
            [(f"合成文献 {i:04}", i % 2) for i in range(1200)],
        )
        db.execute("INSERT INTO paper_tags SELECT id,1 FROM papers WHERE id%3=0")
        db.executemany(
            "INSERT INTO paper_pdf_links VALUES(?,?)",
            [(i, f"https://example.org/paper/{i}.pdf") for i in range(1, 1201)],
        )
        queries = []
        db.set_trace_callback(queries.append)
        papers = list_papers(db, {}, "", False)
        db.set_trace_callback(None)
    assert len(papers) == 1200
    # Seven batches for metadata and attachments, one for all optional PDF links.
    assert len(queries) == 8
    assert sum("FROM paper_pdf_links" in sql for sql in queries) == 1
    assert papers[0]["pdf_urls"] == ["https://example.org/paper/1200.pdf"]
    assert papers[0]["title"] == "合成文献 1199"
    assert papers[0]["tag_ids"] == [1]
    response = client.get("/api/papers?tag_id=1&favorite=true")
    assert len(response.json()) == 200
    result = client.get("/api/papers", params={"q": "sYnth 1199 合成"})
    assert result.json() == papers[:1]
    assert client.get("/api/papers?trash=true").json() == []
