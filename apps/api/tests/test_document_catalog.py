"""The sidebar reads one compact page; only the selected draft includes its full body."""

import json

from researchflow.store import database

URL = "/api/documents/catalog"


def test_catalog_focus_and_search_do_not_load_other_bodies(client):
    with database() as db:
        db.executemany(
            "INSERT INTO documents(kind,title,body,tags) VALUES('note',?,?,?)",
            [
                (
                    f"第{i:03}篇",
                    "## 计划\n\n" + "测量" * 4096 + f" / Sample_{i}%",
                    "[2]" if i % 2 else "[]",
                )
                for i in range(1, 94)
            ],
        )
    report = client.post("/api/documents", json={"kind": "report", "title": "其他文档"}).json()
    query = {"kind": "note", "page": 2}
    response = client.get(URL, params=query)
    assert response.status_code == 200
    result = response.json()
    assert len(response.content) < 16_000 and "active" not in result
    assert result["total"] == 93 and result["page"] == 2
    assert all("body" not in item and "evidence" not in item for item in result["items"])
    row = result["items"][0]
    assert row["preview"].startswith("计划") and "##" not in row["preview"]

    query["focus"] = row["id"]
    result = client.get(URL, params=query).json()
    assert result["active"]["id"] == row["id"]
    assert len(result["active"]["body"]) > 8000
    assert client.get(URL, params={**query, "focus": report["id"]}).json()["active"] is None

    filtered = client.get(URL, params={"kind": "note", "q": "ＳＡＭＰＬＥ_3%", "tag_id": 2}).json()
    assert [item["title"] for item in filtered["items"]] == ["第003篇"]
    assert client.get(URL, params={"kind": "note", "tag_id": 2}).json()["total"] == 47
    assert client.get(URL, params={"kind": "report", "focus": 0}).json()["active"] == report


def test_citations_are_generated_in_selection_order_from_live_records(client):
    data = [
        {"title": "光学", "authors": ["A", "B"], "year": 2024, "doi": "10.1234/sample"},
        {"title": "System methods", "journal": "Example", "year": 2025},
    ]
    one, two = [client.post("/api/papers", json=item).json()["id"] for item in data]
    path = "/api/documents/references"
    response = client.post(path, json={"ids": [two, one, two]})
    assert response.status_code == 200
    assert response.json() == ["System methods. Example. 2025", "A, B. 光学. 2024. 10.1234/sample"]
    assert client.delete("/api/papers/" + str(one)).is_success
    assert client.post(path, json={"ids": [two, one]}).status_code == 409
    assert json.loads(client.post(path, json={"ids": [two]}).content) == [
        "System methods. Example. 2025"
    ]
