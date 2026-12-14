"""Synthetic Zotero exports and PDFs only. No local attachment paths are dereferenced."""

import json
from hashlib import sha256
from io import BytesIO

import pytest
from reportlab.pdfgen.canvas import Canvas


def pdf(title="An uploaded file", heading="Demo", filename="method.pdf"):
    data = BytesIO()
    doc = Canvas(data, invariant=1)
    doc.setTitle(title)
    doc.drawString(80, 710, heading)
    doc.drawString(80, 670, "References")
    doc.drawString(80, 630, "DOI:10.1111/ignore")
    doc.showPage()
    doc.save()
    return {"file": (filename, data.getvalue())}


def book(**kwargs):
    return {"file": ("selected.json", json.dumps([{"title": "A sample", **kwargs}]).encode())}


def preview(client, files):
    response = client.post("/api/bibliography/preview", files=files)
    assert response.status_code == 200, response.text
    assert response.json()["sha256"] == sha256(files["file"][1]).hexdigest()
    return response.json()


@pytest.mark.parametrize(
    ("name", "text"),
    [
        (
            "a.bib",
            r"""@article{a,title={Paper},
        file={Full Text:C\:\\private\\One\_File.pdf:application/pdf;PDF:files/1/Other%20File.PDF:application/pdf}}""",
        ),
        (
            "a.ris",
            "TY  - JOUR\nTI  - Paper\nL1  - file:///private/One_File.pdf\nL1  - files/2/Other%20File.PDF\nER  - \n",
        ),
        (
            "a.json",
            json.dumps(
                {
                    "items": [
                        {
                            "title": "Paper",
                            "attachments": [
                                {"path": "file:///private/One_File.pdf"},
                                {"filename": "Other File.PDF"},
                                {"path": "secret.txt"},
                            ],
                        }
                    ]
                }
            ),
        ),
    ],
)
def test_bibliography_returns_only_pdf_basenames(client, name, text):
    result = preview(client, {"file": (name, text.encode())})
    assert result["entries"][0]["filenames"] == ["One_File.pdf", "Other File.PDF"]
    assert "private" not in str(result)
    assert client.get("/api/papers").json() == []


def test_preview_finds_identifiers_and_respects_arxiv_versions(client):
    for record in [
        {"title": "One", "doi": "10.1234/ABC", "notes": "personal"},
        {"title": "Two", "arxiv_id": "2301.10000v2"},
        {"title": "Three", "arxiv_id": "2301.10000v1"},
        {"title": "A: normalised Title"},
    ]:
        assert client.post("/api/papers", json=record).status_code == 201
    result = preview(client, pdf("A normalised title", "doi: 10.1234/ABC. arXiv:2301.10000v2"))
    assert result["dois"] == ["10.1234/abc"]
    assert result["arxiv_ids"] == ["2301.10000v2"]
    assert {r["id"] for r in result["candidates"]} == {1, 2, 4}
    assert "personal" not in str(result)
    assert preview(client, book(doi="10.1234/abc"))["entries"][0]["id"] == 1


def test_target_keeps_notes_tags_and_old_versions_on_repeat(client):
    client.post("/api/tags", json={"name": "old"})
    client.post("/api/papers", json={"title": "A sample", "notes": "mine", "tag_ids": [1]})
    old = pdf(heading="Initial")
    client.post("/api/papers/1/versions", files=old)
    source = book(doi="10.1111/sample", notes="incoming", keywords="new")
    digest = preview(client, source)["sha256"]
    body = {"targets": '{"0":1}', "expected_sha256": digest}
    result = client.post(
        "/api/bibliography/import?summary=true&with_ids=true", files=source, data=body
    )
    assert result.json() == {"paper_ids": [1], "imported": 0, "duplicates": 1}
    new = pdf(heading="Revised")
    scan = preview(client, new)
    assert scan["candidates"][0]["filenames"] == ["method.pdf"]
    for duplicate in (False, True):
        details = client.post(
            "/api/papers/import",
            files=new,
            data={"paper_id": "1", "expected_sha256": scan["sha256"]},
        ).json()
        assert details["duplicate"] is duplicate
        assert details["notes"] == "mine" and details["doi"] == "10.1111/sample"
        assert details["tag_ids"] == [1, 2]
        assert len(details["versions"]) == 2
    renamed = {"file": ("renamed.pdf", old["file"][1])}
    assert preview(client, renamed)["owner_id"] == 1
    assert (
        client.post("/api/papers/import", files=renamed, data={"paper_id": 1}).json()["version_id"]
        == 2
    )
    assert client.get("/api/papers/1/pdf?version_id=1").content == old["file"][1]


def test_invalid_or_stale_target_cannot_move_pdf_or_overwrite_record(client):
    client.post("/api/papers", json={"title": "A sample", "doi": "10.1111/first"})
    other = client.post("/api/papers/import", files=pdf()).json()
    assert other["id"] == 2
    for files, data, code in [
        (book(), {"targets": '{"1":1}'}, 422),
        (book(doi="10.1111/other"), {"targets": '{"0":1}'}, 409),
        (book(), {"expected_sha256": "stale"}, 409),
        (book(), {"targets": '{"0":2}'}, 409),
    ]:
        assert client.post("/api/bibliography/import", files=files, data=data).status_code == code
    assert client.post("/api/papers/import", files=pdf(), data={"paper_id": 1}).status_code == 409
    second = pdf(heading="A different article")
    assert (
        client.post(
            "/api/papers/import",
            files=second,
            data={"paper_id": 1, "expected_sha256": preview(client, pdf())["sha256"]},
        ).status_code
        == 409
    )
    client.delete("/api/papers/1")
    assert client.post("/api/papers/import", files=second, data={"paper_id": 1}).status_code == 409
    assert client.get("/api/papers/1").json()["versions"] == []
    assert client.get("/api/papers/2").json()["versions"] == other["versions"]
