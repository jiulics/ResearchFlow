"""Private synthetic projects and a temporary database. No model requests."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest

from researchflow.services import glossary


@pytest.fixture
def linked(client):
    paper = client.post("/api/papers", json={"title": "Synthetic glossary"}).json()["id"]
    projects = []
    for name in ["甲项目", "乙项目"]:
        data = {"name": name, "paper_ids": [paper]}
        item = client.post("/api/projects", json=data).json()
        projects.append("/api/glossaries/" + str(item["id"]))
    return {"paper_id": paper}, *projects


def latest(client, url, params):
    response = client.get(url, params={"editing": "true", **params})
    assert response.status_code == 200
    return response.json()


def test_original_contract_and_lossless_editor(client, linked):
    owner, url, _ = linked
    assert client.get(url).json() == {"body": ""}
    assert client.put(url, json={"body": " \nA = 甲 "}).json() == {"body": "A = 甲"}
    current = latest(client, url, owner)
    raw = "\ufeff  A\t甲\r\nB\t乙\r\n \r\n"
    payload = {"expected_revision": current["revision"], "body": raw, **owner}
    result = client.put(url, json=payload)
    assert result.status_code == 200
    assert result.json()["revision"] != current["revision"]
    assert result.json() == latest(client, url, owner)
    assert client.get(url).json() == {"body": raw}
    cfg = {"glossary": "common"}
    project_id = int(url.rsplit("/", 1)[1])
    actual = glossary.apply(cfg, owner["paper_id"], project_id)
    assert actual["glossary"] == "common\n优先使用项目术语\nA\t甲\r\nB\t乙"


def test_blank_original_does_not_change_model_context(client, linked):
    owner, url, _ = linked
    revision = latest(client, url, owner)["revision"]
    data = {"expected_revision": revision, "body": "\ufeff \t\r\n", **owner}
    assert client.put(url, json=data).json()["body"] == data["body"]
    config = {"glossary": "common"}
    assert glossary.apply(config, owner["paper_id"], int(url.rsplit("/", 1)[1])) == config


def test_two_windows_cannot_overwrite_and_revision_belongs_to_project(client, linked):
    owner, url, other = linked
    revision = latest(client, url, owner)["revision"]
    request = {"body": "local", "expected_revision": revision, **owner}
    assert client.put(other, json=request).status_code == 409
    assert client.get(other).json() == {"body": ""}
    barrier = Barrier(2)

    def submit(word):
        barrier.wait(timeout=15)
        return client.put(url, json={**request, "body": word})

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(submit, ("alpha", "beta")))
    assert sorted(res.status_code for res in results) == [200, 409]
    winner = next(res.json() for res in results if res.is_success)
    assert winner == latest(client, url, owner)
    request["expected_revision"] = winner["revision"]
    assert client.put(url, json=request).json()["body"] == "local"


def test_removed_membership_prevents_stale_project_write(client, linked):
    owner, url, _ = linked
    current = latest(client, url, owner)
    endpoint = "/api/papers/" + str(owner["paper_id"])
    assert client.patch(endpoint, json={"project_ids": []}).is_success
    assert client.get(url, params=owner).status_code == 422
    data = {"body": "stale", "expected_revision": current["revision"], **owner}
    assert client.put(url, json=data).status_code == 422
    assert client.get(url).json() == {"body": ""}


def test_size_and_revision_validation_preserves_previous_content(client, linked):
    owner, url, _ = linked
    revision = latest(client, url, owner)["revision"]
    payload = {"body": "词" * 16001, "expected_revision": revision, **owner}
    assert client.put(url, json=payload).status_code == 422
    assert (
        client.put(url, json={**payload, "body": "x", "expected_revision": "?"}).status_code == 422
    )
    assert client.put(url, json={**payload, "body": "词" * 16000}).is_success
