"""Draft identity and atomic correction checks using a synthetic PDF and model."""

from concurrent.futures import ThreadPoolExecutor

import pytest

from researchflow.services import model

from .test_translation import paper, wait


@pytest.fixture
def translated(client, monkeypatch):
    monkeypatch.setattr(model, "complete", lambda *_: "译文")
    base = paper(client)
    for language in ("中文", "英文"):
        job = client.post(base + "/translate", json={"page": 1, "language": language}).json()
        wait(client, job["id"])
    return base


def read(client, base, **params):
    result = client.get(base + "/translations", params={"editing": True} | params)
    assert result.status_code == 200, result.text
    return result.json()[0]


def edit(client, base, entry, text="修订", **params):
    payload = {
        "language": entry["language"],
        "fingerprint": entry["fingerprint"],
        "expected_revision": entry["revision"],
        "translated": text,
    }
    return client.put(base + "/translations/1", json=payload | params)


def test_simultaneous_corrections_are_not_last_writer_wins(client, translated):
    record = read(client, translated)
    assert not record["source_changed"]
    assert "revision" not in client.get(translated + "/translations").json()[0]
    with ThreadPoolExecutor(max_workers=2) as pool:
        outcomes = [pool.submit(edit, client, translated, record, text) for text in ("甲", "乙")]
    assert sorted(task.result().status_code for task in outcomes) == [200, 409]
    updated = read(client, translated)
    assert updated["translated"] in ("甲", "乙") and updated["revision"] != record["revision"]
    assert updated["context_id"] == record["context_id"]
    assert edit(client, translated, updated).is_success
    assert read(client, translated, language="英文")["translated"] == "译文"


def test_revision_binds_model_glossary_project_and_language(client, translated):
    project = client.post("/api/projects", json={"name": "显微镜", "paper_ids": [1]}).json()
    options = {"project_id": project["id"]}
    record = read(client, translated)
    specific = read(client, translated, **options)
    assert specific["context_id"] != record["context_id"]
    assert edit(client, translated, specific).status_code == 409
    assert edit(client, translated, record, language="英文").status_code == 409
    glossary = "/api/glossaries/" + str(project["id"])
    assert client.put(glossary, json={"body": "orchard = 果园"}).is_success
    changed = read(client, translated, **options)
    assert changed["context_id"] != specific["context_id"]
    assert edit(client, translated, specific, **options).status_code == 409
    assert edit(client, translated, changed, **options).is_success
    previous = read(client, translated)
    params = {"url": "http://127.0.0.1:11434/v1", "model": "example", "glossary": "术语"}
    assert client.put("/api/model", json=params).is_success
    assert edit(client, translated, previous).status_code == 409
    assert read(client, translated)["context_id"] != previous["context_id"]


def test_ocr_or_new_translation_cannot_be_replaced_by_an_old_draft(client, translated):
    original = read(client, translated)
    assert client.put(translated + "/pages/1", json={"body": "New OCR"}).is_success
    stale = read(client, translated)
    assert stale["source_changed"]
    assert edit(client, translated, stale).status_code == 409
    task = client.post(translated + "/translate", json={"page": 1}).json()
    wait(client, task["id"])
    current = read(client, translated)
    assert not current["source_changed"]
    assert edit(client, translated, original).status_code == 409
    assert read(client, translated)["original"] == "New OCR"
    assert edit(client, translated, current).is_success
