"""Compound filters preserve older saved searches and validate category references."""

import pytest

ENDPOINT = "/api/papers/collections"


def test_combined_and_legacy_collections(client):
    tags = [client.post("/api/tags", json={"name": name}).json()["id"] for name in ["A", "B"]]
    old = {
        "name": "之前收藏",
        "filters": {"search": "alpha", "view": "read", "tag": tags[0], "order": "title"},
    }
    current = {
        "name": "年度在读",
        "filters": {
            "search": "model",
            "view": "favorite",
            "order": "year",
            "author": "Lin",
            "year_from": 2020,
            "year_to": 2024,
            "status": "reading",
            "tags": tags,
        },
    }
    for item in (old, current):
        response = client.post(ENDPOINT, json=item)
        assert response.status_code == 201
        assert response.json()["filters"] == item["filters"]
    assert [entry["filters"] for entry in client.get(ENDPOINT).json()] == [
        current["filters"],
        old["filters"],
    ]
    client.delete(f"/api/tags/{tags[1]}")
    current["name"] = "新收藏"
    assert client.post(ENDPOINT, json=current).status_code == 404


@pytest.mark.parametrize(
    "filters",
    [
        {"year_from": 2023, "year_to": 2022},
        {"year_from": 0},
        {"year_to": 10000},
        {"tags": [0]},
        {"status": "invalid"},
    ],
)
def test_invalid_filters(client, filters):
    response = client.post(ENDPOINT, json={"name": "无效筛选", "filters": filters})
    assert response.status_code == 422
    assert client.get(ENDPOINT).json() == []
