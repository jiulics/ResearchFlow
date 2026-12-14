"""Exercise OCR corrections against real text and raster-only synthetic PDF pages."""

from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from fastapi import HTTPException

from researchflow.services import reading

from .reading_fixture import paper as journal
from .test_fulltext import SEARCH, paper, post, version


def path(record):
    return f"/api/reading/{record['id']}/{record['version_id']}"


def current(client, url):
    response = client.get(url, params={"editing": True})
    assert response.is_success, response.text
    result = response.json()
    assert set(result) == {"body", "ocr", "revision"}
    assert len(result["revision"]) == 64
    return result


def save(client, url, before, body):
    return client.put(url, json={"body": body, "expected_revision": before["revision"]})


def restore(client, url, before):
    return client.post(url + "/restore-text", json={"expected_revision": before["revision"]})


def test_correction_and_native_restore_use_the_same_searchable_cache(client):
    doc = paper(client, "Synthetic", ["Native layer", "Other material"])
    base = path(doc)
    url = base + "/pages/1"
    native = current(client, url)
    assert client.get(url).json() == {"body": "Native layer", "ocr": 0}
    same = save(client, url, native, "Native layer").json()
    assert same["ocr"] == 1 and same["revision"] != native["revision"]
    changed = save(client, url, same, "  Corrected wording  ").json()
    assert changed["revision"] != same["revision"]
    assert current(client, url) == changed
    assert save(client, url, changed, changed["body"]).json() == changed
    assert client.get(url).json() == {"body": "Corrected wording", "ocr": 1}
    assert client.get(base + "/search?q=wording").json()[0]["page"] == 1
    assert post(client, SEARCH, q="wording")["items"][0]["ocr"]
    assert restore(client, url, changed).json() == native
    assert client.get(base + "/search?q=wording").json() == []
    assert post(client, SEARCH, q="wording")["total"] == 0
    assert post(client, SEARCH, q="native")["items"][0]["ocr"] is False
    assert client.get(base + "/paragraphs/1").json()["layout"] != "ocr"
    assert client.put(url, json={"body": "Legacy"}).json() == {"body": "Legacy", "ocr": 1}


def test_scan_can_return_to_empty_and_original_pdf_is_unchanged(client):
    data = journal(count=6)
    doc = client.post("/api/papers/import", files={"file": ("scan.pdf", data)}).json()
    url = path(doc) + "/pages/6"
    blank = current(client, url)
    assert blank["body"] == "" and blank["ocr"] == 0
    corrected = save(client, url, blank, "扫描页\n\n校订文字").json()
    assert client.get(path(doc) + "/paragraphs/6").json()["layout"] == "ocr"
    assert restore(client, url, corrected).json() == blank
    assert client.get(url).json() == {"body": "", "ocr": 0}
    assert client.get(f"/api/papers/{doc['id']}/pdf?version_id={doc['version_id']}").content == data


def test_page_and_pdf_identity_conflicts_leave_text_intact(client):
    first = paper(client, "First", ["Same", "Same"])
    second = version(client, first["id"], "Second", ["Same", "Same"])
    old = path(first) + "/pages/1"
    other_page = path(first) + "/pages/2"
    new = path(second) + "/pages/1"
    start = current(client, old)
    for url in [other_page, new]:
        assert current(client, url)["revision"] != start["revision"]
        assert save(client, url, start, "Wrong target").status_code == 409
        assert restore(client, url, start).status_code == 409
        assert client.get(url).json() == {"body": "Same", "ocr": 0}
    edited = save(client, old, start, "Only old version").json()
    assert restore(client, old, start).status_code == 409
    assert save(client, old, start, "Obsolete").status_code == 409
    assert current(client, old) == edited
    assert restore(client, old, edited).json() == start
    assert client.get(new).json()["body"] == "Same"


def test_validation_and_extraction_failures_do_not_erase_ocr(client, monkeypatch):
    base = path(paper(client, "Checks", ["Native"]))
    url = base + "/pages/1"
    corrected = save(client, url, current(client, url), "Good copy").json()
    for payload in [{}, {"expected_revision": None}, {"expected_revision": "bad"}]:
        assert client.post(url + "/restore-text", json=payload).status_code == 422
    assert client.put(url, json={"body": "Text", "expected_revision": "bad"}).status_code == 422
    assert save(client, url, corrected, "   ").status_code == 422
    assert restore(client, base + "/pages/0", corrected).status_code == 422
    assert save(client, base + "/pages/2", corrected, "Missing").status_code == 422

    def broken(*_):
        raise HTTPException(422, "Extraction failed")

    monkeypatch.setattr(reading, "extract_text", broken)
    assert restore(client, url, corrected).status_code == 422
    assert current(client, url) == corrected


def test_concurrent_edits_have_a_single_winner(client):
    url = path(paper(client, "Parallel", ["Base"])) + "/pages/1"
    before = current(client, url)
    with ThreadPoolExecutor(max_workers=2) as pool:
        tasks = [pool.submit(save, client, url, before, body) for body in ("Edit A", "Edit B")]
    assert sorted(task.result().status_code for task in tasks) == [200, 409]
    winner = next(task.result().json() for task in tasks if task.result().is_success)
    assert current(client, url) == winner


@pytest.mark.parametrize("remove", [False, True], ids=["new-edit", "removed-paper"])
def test_restore_rechecks_pdf_and_ocr_after_extraction(client, monkeypatch, remove):
    doc = paper(client, "Race", ["Native"])
    paper_url = f"/api/papers/{doc['id']}"
    url = path(doc) + "/pages/1"
    first = save(client, url, current(client, url), "Before").json()
    extracting, release = Event(), Event()
    original = reading.extract_text

    def paused(reader, number):
        extracting.set()
        assert release.wait(8)
        return original(reader, number)

    monkeypatch.setattr(reading, "extract_text", paused)
    with ThreadPoolExecutor(max_workers=1) as pool:
        task = pool.submit(restore, client, url, first)
        try:
            assert extracting.wait(4)
            if remove:
                assert client.delete(paper_url).is_success
                latest = first
            else:
                latest = save(client, url, first, "Concurrent edit").json()
        finally:
            release.set()
        assert task.result().status_code == 409
    if remove:
        assert client.post(paper_url + "/restore").is_success
    assert current(client, url) == latest


def test_merged_pdf_edits_follow_the_version_after_undo(client):
    primary = client.post("/api/papers", json={"title": "Shared title"}).json()
    donor = paper(client, "Shared title", ["Scanned print"])
    args = {"keep_id": primary["id"], "source_id": donor["id"], "confirmed": True}
    assert client.post("/api/papers/merge", json=args).is_success
    merged = path({"id": primary["id"], "version_id": donor["version_id"]}) + "/pages/1"
    original = path(donor) + "/pages/1"
    before = current(client, merged)
    latest = save(client, merged, before, "Reviewed wording").json()
    assert client.post(f"/api/papers/{donor['id']}/restore").is_success
    assert restore(client, merged, latest).status_code == 404
    assert current(client, original) == latest
    assert restore(client, original, latest).json() == before
