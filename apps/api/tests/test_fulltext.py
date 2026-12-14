"""Only current, eligible PDFs are searched. Text is always sourced from the shared cache."""

from io import BytesIO

import pytest
from reportlab.pdfgen.canvas import Canvas

from researchflow.library.fulltext import normalize_page
from researchflow.services import reading
from researchflow.store import database

SEARCH = "/api/papers/fulltext/search"
CACHE = "/api/papers/fulltext/cache"


def version(client, key, title, pages):
    stream = BytesIO()
    pdf = Canvas(stream, invariant=1)
    pdf.setTitle(title)
    for text in pages:
        if text:
            pdf.drawString(60, 700, text)
        pdf.showPage()
    pdf.save()
    files = {"file": (title + ".pdf", stream.getvalue(), "application/pdf")}
    response = client.post(f"/api/papers/{key}/versions", files=files)
    assert response.is_success, response.text
    return response.json()


def paper(client, title, pages, **fields):
    row = client.post("/api/papers", json={"title": title, **fields}).json()
    return version(client, row["id"], title, pages)


def ocr(client, doc, page, text):
    path = f"/api/reading/{doc['id']}/{doc['version_id']}/pages/{page}"
    assert client.put(path, json={"body": text}).is_success


def post(client, path, **data):
    response = client.post(path, json=data)
    assert response.is_success, response.text
    return response.json()


def coverage(papers=0, pages=0, cached=0, empty=0):
    return dict(papers=papers, pages=pages, cached=cached, empty=empty)


def test_page_normalization_matches_reader_for_ascii_and_mixed_text():
    for text in (
        "".join(map(chr, range(128))),
        "  multiple\n\t    words ",
        "多 \n 语言 Ａ\u00adBC",
    ):
        assert normalize_page(text) == reading.searchable(text)


def test_search_and_blank_query_never_extract(client, monkeypatch):
    doc = paper(client, "Synthetic", ["native", None, "more pages"])
    client.post("/api/papers", json={"title": "No PDF"})
    ocr(client, doc, 2, "开始 深 \n 度\u00ad 学习 ＋[a] 结束 深度学习 +[A]")
    with database() as db:
        for page, text in [(3, "\n \u2002\t"), (4, "out of bounds")]:
            db.execute("INSERT INTO paper_text VALUES(?,?,?,0)", (doc["sha256"], page, text))

    def forbidden(*args):
        pytest.fail("A search query should not open a PDF")

    monkeypatch.setattr(reading, "open_reader", forbidden)
    monkeypatch.setattr(reading, "extract_text", forbidden)
    for q in ["", " \n\u00ad", "missing", "native", "out of bounds", ".*"]:
        result = post(client, SEARCH, q=q)
        assert result == {
            "coverage": coverage(1, 3, 2, 1),
            "total": 0,
            "page": 1,
            "page_size": 20,
            "items": [],
        }
    matches = post(client, SEARCH, q=" 深度学 习   +[Ａ] ")
    assert matches["coverage"] == coverage(1, 3, 2, 1)
    assert matches["total"] == 1
    assert matches["items"] == [
        {
            "paper_id": doc["id"],
            "version_id": doc["version_id"],
            "title": "Synthetic",
            "page": 2,
            "ocr": True,
            "before": "开始",
            "match": "深度学习 +[a]",
            "after": " 结束深度学习 +[A]",
        }
    ]


def test_filtered_library_and_active_revision_only(client):
    for kind in ["projects", "folders", "tags"]:
        client.post("/api/" + kind, json={"name": "methods"})
    client.post("/api/folders", json={"name": "child", "parent_id": 1})
    client.post("/api/tags", json={"name": "applied"})
    fields = {
        "year": 2025,
        "authors": ["Chen Lin"],
        "project_ids": [1],
        "folder_ids": [2],
        "status": "reading",
        "tag_ids": [1, 2],
        "favorite": True,
    }
    first = paper(client, "Active", ["past"], **fields)
    ocr(client, first, 1, "Past OCR")
    latest = version(client, first["id"], "Newest", ["Present result", None])
    paper(client, "Active without both", ["present again"], **(fields | {"tag_ids": [2]}))
    hidden = paper(client, "Active removed", ["present in trash"], **fields)
    ocr(client, hidden, 1, "Present in trash")
    client.delete("/api/papers/" + str(hidden["id"]))
    filters = {
        "search": "active",
        "tags": [1, 2],
        "view": "favorite",
        "folder": 1,
        "project": 1,
        "status": "reading",
        "year_from": 2024,
        "year_to": 2026,
        "author": "lin",
    }
    assert post(client, SEARCH, filters=filters)["coverage"] == coverage(1, 2)
    assert post(client, CACHE, filters=filters) == {"next": None, "processed": 2, "failed": 0}
    found = post(client, SEARCH, filters=filters, q="present")
    assert found["coverage"] == coverage(1, 2, 2, 1)
    assert found["items"][0]["version_id"] == latest["version_id"]
    assert found["items"][0]["ocr"] is False
    assert post(client, SEARCH, filters=filters, q="past")["total"] == 0
    assert post(client, SEARCH)["coverage"] == coverage(2, 3, 2, 1)
    client.patch("/api/papers/1", json={"version_id": first["version_id"]})
    assert post(client, SEARCH, q="past", filters=filters)["items"][0]["ocr"]
    assert post(client, SEARCH, q="present", filters=filters)["total"] == 0


def test_borrowed_pdf_returns_reader_identity_and_undo(client):
    client.post("/api/papers", json={"title": "Active"})
    other = paper(client, "Active", ["one match"])
    args = {"keep_id": 1, "source_id": 2, "confirmed": True}
    assert client.post("/api/papers/merge", json=args).is_success
    assert post(client, CACHE)["processed"] == 1
    result = post(client, SEARCH, q="match")
    assert result["total"] == 1 and result["coverage"] == coverage(1, 1, 1)
    assert result["items"][0]["paper_id"] == 1
    assert result["items"][0]["version_id"] == other["version_id"]
    assert client.post("/api/papers/2/restore").is_success
    assert post(client, SEARCH, q="match")["items"][0]["paper_id"] == 2


@pytest.mark.parametrize(
    "path,payload",
    [
        (SEARCH, {"page": 0}),
        (SEARCH, {"q": "a" * 1001}),
        (SEARCH, {"filters": {"view": "trash"}}),
        (SEARCH, {"filters": {"year_from": 2026, "year_to": 2025}}),
        (CACHE, {"after": {"paper_id": 1}}),
        (CACHE, {"after": {"paper_id": True, "page": 3}}),
        (CACHE, {"after": {"paper_id": 1, "page": 0}}),
        (CACHE, {"ocr": True}),
    ],
)
def test_invalid_query_or_cursor(client, path, payload):
    assert client.post(path, json=payload).status_code == 422
