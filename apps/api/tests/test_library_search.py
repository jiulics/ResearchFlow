"""Local, synthetic library acceptance tests. No public metadata queries."""

import json

from .test_library import pdf

SEARCH = "/api/papers/search"
IMPORT = "/api/bibliography/import"


def upload(client, entries, *, summary=True, **fields):
    result = client.post(
        IMPORT,
        params={"summary": summary},
        data=fields,
        files={"file": ("synthetic.json", json.dumps(entries, ensure_ascii=False).encode())},
    )
    assert result.status_code == 201, result.text
    return result.json()


def post(client, path, **body):
    response = client.post(path, json=body)
    assert response.is_success, response.text
    return response.json()


def test_large_library_selection_export_and_preview_agree(client):
    project = post(client, "/api/projects", name="Synthetic")["id"]
    folder = post(client, "/api/folders", name="Methods")["id"]
    child = post(client, "/api/folders", name="Archive", parent_id=folder)["id"]
    records = [
        {
            "title": f"Study {i:04d}",
            "DOI": f"10.99999/study-{i}",
            "issued": {"date-parts": [[2001 + i % 20]]},
            "author": [{"given": "Mei", "family": "Lin" if i % 3 == 0 else "Wang"}],
            "abstract": "Synthetic text " * 35,
            "keyword": "中文；合成，基础、中文" + (";Even" if not i % 2 else ""),
        }
        for i in range(1200)
    ]
    assert upload(client, records, project_id=project, folder_id=child) == {
        "imported": 1200,
        "duplicates": 0,
    }
    for record in records:
        record["DOI"] = "https://doi.org/" + record["DOI"].upper()
    assert upload(client, records) == {"imported": 0, "duplicates": 1200}
    tags = {tag["name"]: tag["id"] for tag in client.get("/api/tags").json()}
    assert set(tags) == {"中文", "合成", "基础", "Even"}
    filters = {
        "author": "MEI LIN",
        "year_from": 2011,
        "year_to": 2020,
        "status": "unread",
        "tags": [tags["Even"], tags["中文"], tags["中文"]],
        "tag": tags["Even"],
        "project": project,
        "folder": folder,
        "order": "title",
        "search": "synthetic 基础",
    }
    expected = [i + 1 for i in range(1200) if i % 6 == 0 and i % 20 >= 10]
    first = post(client, SEARCH, filters=filters)
    last = post(client, SEARCH, filters=filters, page=999)
    assert first["stats"] == {"all": 1200, "favorite": 0, "inbox": 0, "trash": 0}
    assert first["total"] == last["total"] == len(expected) == 100
    assert len(first["items"]) == len(last["items"]) == first["page_size"] == 50
    assert first["page"] == 1 and last["page"] == 2
    assert not {"abstract", "notes", "versions", "attachments"}.intersection(first["items"][0])
    assert [item["id"] for item in first["items"] + last["items"]] == expected
    assert post(client, SEARCH + "/count", filters=filters) == {"total": len(expected)}
    assert post(client, SEARCH + "/ids", filters=filters) == {"ids": expected}
    exported = post(client, "/api/bibliography/export", filters=filters, format="json")
    assert [int(item["id"]) for item in exported] == expected
    assert exported[0]["abstract"] == records[expected[0] - 1]["abstract"]
    assert post(client, SEARCH, filters={"view": "inbox"}, page=4)["page"] == 1


def test_search_understands_links_versions_attachments_and_merged_records(client):
    post(
        client,
        "/api/papers",
        title="合成测试",
        url="https://example.invalid/archive/alpha",
        favorite=True,
    )
    post(client, "/api/papers", title="合成测试", arxiv_id="arXiv:2410.00001v2")
    for revision in ("old-appendix", "current"):
        result = client.post(
            "/api/papers/2/versions", files={"file": (revision + ".pdf", pdf(revision))}
        )
        assert result.status_code == 201
    result = client.post(
        "/api/papers/2/attachments", files={"file": ("附录-SPLIT.txt", b"file-contents")}
    )
    assert result.status_code == 201
    post(client, "/api/papers/merge", keep_id=1, source_id=2, confirmed=True)
    query = "archive/alpha 旧"
    assert post(client, SEARCH, filters={"search": query})["total"] == 0
    query = "archive/alpha old-appendix ＳＰＬＩＴ https://arxiv.org/pdf/2410.00001v2.pdf"
    result = post(client, SEARCH, filters={"search": query, "view": "favorite"})
    assert result["stats"] == {"all": 1, "favorite": 1, "inbox": 1, "trash": 1}
    assert result["items"][0]["id"] == 1 and result["items"][0]["page_count"] == 2
    assert client.get("/api/papers", params={"q": query}).json()[0]["id"] == 1
    assert post(client, SEARCH, filters={"search": "file-contents"})["total"] == 0
    assert post(client, SEARCH, trash=True)["items"][0]["merged_into"] == 1


def test_equivalent_urls_keep_versions_notes_and_trash_separate(client):
    entries = [
        {
            "title": "Original",
            "date": "2024年8月",
            "keyword": None,
            "URL": "https://doi.org/10.99999/DEMO%2FABC?from=test",
            "note": "preserve",
        },
        {"title": "Repeat", "DOI": "doi:10.99999/demo/abc", "keyword": "Review"},
        {"title": "v1", "URL": "https://arxiv.org/pdf/2401.12345v1.pdf#page=2"},
        {"title": "v1 repeat", "arxiv_id": "ARXIV: 2401.12345v1"},
        {"title": "v2", "arxiv_id": "http://arxiv.org/abs/2401.12345v2"},
    ]
    result = upload(client, entries, summary=False)
    assert (result["imported"], result["duplicates"]) == (3, 2)
    assert [entry["id"] for entry in result["papers"]] == [1, 1, 2, 2, 3]
    assert result["papers"][1]["notes"] == "preserve"
    assert result["papers"][0]["year"] == 2024
    assert post(client, SEARCH + "/ids", filters={"search": "DOI： 10.99999/demo/abc"}) == {
        "ids": [1]
    }
    assert post(client, SEARCH + "/ids", filters={"search": "arXiv: 2401.12345v2"}) == {"ids": [3]}
    assert post(
        client, SEARCH + "/ids", filters={"search": "https://doi.org/10.99999/demo/ABC"}
    ) == {"ids": [1]}
    assert client.delete("/api/papers/1").status_code == 204
    folder = post(client, "/api/folders", name="New")["id"]
    assert upload(client, [entries[1] | {"keyword": "New"}], folder_id=folder)["duplicates"] == 1
    restored = post(client, "/api/papers/1/restore")
    assert not restored["folder_ids"] and restored["tag_ids"] == [1]
    assert [tag["name"] for tag in client.get("/api/tags").json()] == ["Review"]


def test_invalid_filters_and_lost_last_page(client):
    assert client.post(SEARCH, json={"page": 0}).status_code == 422
    assert (
        client.post(SEARCH, json={"filters": {"year_from": 2022, "year_to": 2021}}).status_code
        == 422
    )
    assert client.post(SEARCH + "/ids", json={"trash": True}).status_code == 422
    upload(client, [{"title": f"Article {i}"} for i in range(51)])
    assert post(client, SEARCH, page=2)["items"][0]["id"] == 1
    assert client.delete("/api/papers/1").status_code == 204
    refreshed = post(client, SEARCH, page=2)
    assert refreshed["page"] == 1 and refreshed["total"] == 50


def test_import_assigns_chosen_tags_and_keeps_file_keywords(client):
    one = post(client, "/api/tags", name="First")["id"]
    two = post(client, "/api/tags", name="Second")["id"]
    entries = [{"title": "Manual and source", "DOI": "10.99999/local", "keyword": "Third"}]
    result = upload(client, entries, summary=False, tag_id=[one, two, two])
    assert result["papers"][0]["tag_ids"] == [one, two, 3]
    doc = pdf("Assigned")
    result = client.post(
        "/api/papers/import", data={"tag_id": [one, two]}, files={"file": ("paper.pdf", doc)}
    )
    assert result.json()["tag_ids"] == [one, two]
    assert client.delete("/api/papers/2").status_code == 204
    duplicate = client.post(
        "/api/papers/import", data={"tag_id": 3}, files={"file": ("paper.pdf", doc)}
    )
    assert duplicate.json()["tag_ids"] == [one, two]
    response = client.post(
        IMPORT,
        data={"tag_id": [one, 9999]},
        files={"file": ("test.json", json.dumps([{"title": "Invalid tag"}]).encode())},
    )
    assert response.status_code == 422
    assert post(client, SEARCH + "/count", filters={}) == {"total": 1}
