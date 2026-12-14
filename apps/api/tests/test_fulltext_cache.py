"""Bounded cache work, resume cursors and revalidation after extraction."""

import sqlite3
from hashlib import sha256

import pytest
from fastapi import HTTPException

from researchflow.library.fulltext import Query, scan
from researchflow.library.organize import Filters
from researchflow.services import reading
from researchflow.store import database

from .test_fulltext import CACHE, SEARCH, coverage, ocr, paper, post, version
from .test_library import pdf


def test_skip_ocr_resume_once_per_pdf_and_paginate_matches(client, monkeypatch):
    first = paper(client, "Zeta", ["needle twice needle"] * 36)
    second = paper(client, "Alpha", ["needle"])
    ocr(client, first, 2, "a" * 120 + "NEEDLE " + "b" * 120)
    opened = []
    original = reading.open_reader

    def track(doc):
        opened.append(doc["id"])
        return original(doc)

    monkeypatch.setattr(reading, "open_reader", track)

    filters = {"order": "title"}
    first_batch = post(client, CACHE, filters=filters)
    assert first_batch == {"next": {"paper_id": 1, "page": 33}, "processed": 32, "failed": 0}
    assert post(client, SEARCH)["coverage"] == coverage(2, 37, 33)
    # Starting a new pass after an interruption skips completed pages.
    second_batch = post(client, CACHE, filters=filters)
    assert second_batch == {"next": {"paper_id": 1, "page": 36}, "processed": 3, "failed": 0}
    assert post(client, CACHE, after=second_batch["next"]) == {
        "next": None,
        "processed": 1,
        "failed": 0,
    }
    assert post(client, CACHE) == {"next": None, "processed": 0, "failed": 0}
    assert opened == [first["version_id"]] * 2 + [second["version_id"]]

    page1 = post(client, SEARCH, q="needle", filters=filters)
    page2 = post(client, SEARCH, q="needle", filters=filters, page=2)
    assert page1["coverage"] == coverage(2, 37, 37)
    assert page1["page"] == 1 and page1["total"] == 37 and page1["page_size"] == 20
    assert len(page1["items"]) == 20 and len(page2["items"]) == 17
    assert (
        page2["page"] == 2 and post(client, SEARCH, q="needle", filters=filters, page=99) == page2
    )
    assert page1["items"][0]["title"] == "Alpha"
    rows = page1["items"][1:] + page2["items"]
    assert [item["page"] for item in rows] == list(range(1, 37))
    assert rows[1]["ocr"] and rows[1]["match"] == "NEEDLE"
    assert rows[1]["before"] == "a" * 42 and rows[1]["after"] == " " + "b" * 59
    assert not rows[0]["ocr"] and rows[0]["after"] == " twice needle"


def test_failed_pages_progress_and_retry_on_next_pass(client, monkeypatch):
    paper(client, "A", ["first", "second"])
    paper(client, "B", ["third"])
    extract = reading.extract_text

    def skip(reader, page):
        if page == 1:
            raise HTTPException(422, "cannot extract this page")
        return extract(reader, page)

    monkeypatch.setattr(reading, "extract_text", skip)
    first = post(client, CACHE)
    assert first == {"processed": 1, "failed": 1, "next": {"paper_id": 1, "page": 2}}
    assert post(client, CACHE, after=first["next"]) == {"next": None, "processed": 0, "failed": 1}
    assert post(client, SEARCH)["coverage"] == coverage(2, 3, 1)
    monkeypatch.setattr(reading, "extract_text", extract)
    next_pass = post(client, CACHE)
    assert next_pass["processed"] == 1
    assert post(client, CACHE, after=next_pass["next"])["processed"] == 1
    assert post(client, SEARCH)["coverage"] == coverage(2, 3, 3)


def test_unopenable_pdf_does_not_trap_cursor(client, monkeypatch):
    paper(client, "A", ["page"] * 33)

    def damaged(doc):
        raise HTTPException(422, "unreadable")

    monkeypatch.setattr(reading, "open_reader", damaged)
    first = post(client, CACHE)
    assert first == {"processed": 0, "failed": 32, "next": {"paper_id": 1, "page": 32}}
    assert post(client, CACHE, after=first["next"]) == {"next": None, "processed": 0, "failed": 1}
    assert post(client, SEARCH)["coverage"] == coverage(1, 33)


def test_concurrent_ocr_wins_during_batch(client, monkeypatch):
    doc = paper(client, "Article", ["native", "native"])

    def concurrent(reader, page):
        with database() as db:
            db.execute(
                "INSERT INTO paper_text VALUES(?,?,?,1)", (doc["sha256"], page, "correction")
            )
        if page == 2:
            raise HTTPException(422, "native extraction failed")
        return "native"

    monkeypatch.setattr(reading, "extract_text", concurrent)
    assert post(client, CACHE) == {"next": None, "processed": 2, "failed": 0}
    assert post(client, SEARCH, q="native")["total"] == 0
    items = post(client, SEARCH, q="correction")["items"]
    assert [r["ocr"] for r in items] == [True, True]


@pytest.mark.parametrize(
    "edit",
    [
        "UPDATE papers SET deleted_at='now'",
        "DELETE FROM papers",
        "UPDATE papers SET version_id=1",
        "UPDATE papers SET favorite=0",
    ],
)
def test_recheck_scope_and_pdf_before_inserting(client, monkeypatch, edit):
    paper(client, "Original", ["old"], favorite=True)
    version(client, 1, "Newer", ["new"])

    def change(reader, page):
        with database() as db:
            db.execute(edit)
        return "material from a superseded version"

    monkeypatch.setattr(reading, "extract_text", change)
    result = post(client, CACHE, filters={"view": "favorite"})
    assert result == {"processed": 0, "failed": 1, "next": None}
    with database() as db:
        assert not db.execute("SELECT 1 FROM paper_text").fetchone()


def test_metadata_batch_boundary_without_reading_any_pdf_bytes(client):
    def allow_metadata_only(action, table, column, *rest):
        if action == sqlite3.SQLITE_READ and table == "paper_versions" and column == "content":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    with database() as db:
        for key in range(1, 131):
            title = f"Synthetic {key:03}"
            data = pdf(title, 1)
            digest = sha256(data).hexdigest()
            db.execute(
                "INSERT INTO papers(title,authors,status,version_id) VALUES(?,'[]','unread',?)",
                (title, key),
            )
            db.execute(
                """INSERT INTO paper_versions(paper_id,filename,sha256,content,page_count,created_at)
                   VALUES(?,'demo.pdf',?,?,1,'2026')""",
                (key, digest, data),
            )
            db.execute("INSERT INTO paper_text VALUES(?,1,?,1)", (digest, "Keyword " + "x" * 10000))
        db.set_authorizer(allow_metadata_only)
        assert scan(db, Query())["coverage"] == coverage(130, 130, 130)
        found = scan(db, Query(filters=Filters(order="title"), q="keyword", page=7))
        assert found["total"] == 130 and found["page"] == 7
        assert [item["paper_id"] for item in found["items"]] == list(range(121, 131))
        assert all(len(item["after"]) == 60 for item in found["items"])
