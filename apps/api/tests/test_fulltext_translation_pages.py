"""Bounded lookup, native paragraph order and page identity for saved translations."""

import sqlite3
from hashlib import sha256
from io import BytesIO

from reportlab.pdfgen.canvas import Canvas

from researchflow.library.fulltext import Query, scan
from researchflow.services import model, reading
from researchflow.store import database

from .test_fulltext import ocr, paper
from .test_fulltext_translation import blocked, coverage, save, translated
from .test_library import pdf
from .test_ocr_editing import path
from .test_translation import wait
from .test_translation_native import revert
from .test_translation_writeback import start


def test_first_match_only_order_pagination_and_context(client):
    doc = paper(client, "Zeta", ["Native"] * 45)
    other = paper(client, "Alpha", ["First"])
    save(other, "First", "a" * 120 + "NEEDLE" + "b" * 120)
    with database() as db:
        db.executemany(
            "INSERT INTO translations VALUES(?,?,'key','中文','Native','needle twice needle','2026')",
            [(doc["sha256"], i) for i in range(45, 0, -1)],
        )
    filters = {"order": "title"}
    first, second, last = [translated(client, "needle", filters=filters, page=n) for n in [1, 2, 3]]
    assert first["coverage"] == coverage(2, 46, 46)
    assert first["total"] == 46 and first["page_size"] == 20
    assert len(first["items"]) == len(second["items"]) == 20
    assert last["page"] == 3 and last == translated(client, "needle", filters=filters, page=99)
    alpha, *rest = first["items"]
    assert alpha["title"] == "Alpha" and alpha["match"] == "NEEDLE"
    assert alpha["before"] == "a" * 42 and alpha["after"] == "b" * 60
    rows = rest + second["items"] + last["items"]
    assert [item["page"] for item in rows] == list(range(1, 46))
    assert all(item["title"] == "Zeta" and item["after"] == " twice needle" for item in rows)


def test_native_paragraph_order_checked_once_per_pdf_without_recaching(client, monkeypatch):
    stream = BytesIO()
    pdf = Canvas(stream, invariant=1)
    for _ in range(12):
        pdf.drawString(50, 620, "Bottom paragraph")
        pdf.drawString(50, 710, "Top paragraph")
        pdf.showPage()
    pdf.save()
    doc = client.post("/api/papers/import", files={"file": ("order.pdf", stream.getvalue())}).json()
    base = path(doc)
    monkeypatch.setattr(model, "complete", lambda _, text, cfg: "译 " + text)
    wait(client, start(client, base, all_pages=True, paragraphs=True))
    assert client.get(base + "/search?q=bottom").is_success
    opened = []
    original = reading.open_reader

    def track(doc):
        opened.append(doc["id"])
        return original(doc)

    monkeypatch.setattr(reading, "open_reader", track)
    monkeypatch.setattr(reading, "extract_text", blocked)
    result = translated(client, "译")
    assert result["total"] == 12 and result["coverage"] == coverage(1, 12, 12)
    assert opened == [doc["version_id"]]


def test_restore_native_or_empty_page_excludes_ocr_draft(client):
    doc = paper(client, "OCR", ["nowhere", None])
    for page in [1, 2]:
        ocr(client, doc, page, "now here")
        save(doc, "now here", "识别稿", page=page)
    assert translated(client, "识别稿")["total"] == 2
    for page in [1, 2]:
        revert(client, path(doc) + f"/pages/{page}")
    result = translated(client, "识别稿")
    assert result["total"] == 0 and result["coverage"] == coverage(1, 2, 0, 2)
    assert translated(client)["coverage"] == result["coverage"]


def test_metadata_batches_do_not_read_binaries_or_issue_per_page_queries(client, monkeypatch):
    def reject_binary(action, table, column, *_):
        if action == sqlite3.SQLITE_READ and table == "paper_versions" and column == "content":
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK

    monkeypatch.setattr(reading, "open_reader", blocked)
    with database() as db:
        for key in range(1, 131):
            title = f"Synthetic {key:03}"
            data = pdf(title, 3)
            digest = sha256(data).hexdigest()
            db.execute(
                "INSERT INTO papers(title,authors,status,version_id) VALUES(?,'[]','unread',?)",
                (title, key),
            )
            db.execute(
                """INSERT INTO paper_versions(paper_id,filename,sha256,content,page_count,created_at)
                   VALUES(?,'demo.pdf',?,?,3,'2026')""",
                (key, digest, data),
            )
            db.executemany(
                """INSERT INTO translations VALUES(?,?,?,'中文','Source',?,'2026')""",
                [
                    (digest, n, variant, text)
                    for n in range(1, 4)
                    for variant, text in [("old", "history" * 500), ("new", "present")]
                ],
            )
        before = db.total_changes
        db.set_authorizer(reject_binary)
        calls = []
        db.set_trace_callback(calls.append)
        query = Query(filters={"order": "title"}, source="translation", q="present", page=20)
        result = scan(db, query)
        assert result["coverage"] == coverage(130, 390, 390) and result["total"] == 390
        assert len(result["items"]) == 10 and result["items"][-1]["paper_id"] == 130
        assert sum("translations" in sql for sql in calls) <= 130
        assert db.total_changes == before
