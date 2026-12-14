"""Paper identity, attachments, versions and reading anchors."""

from hashlib import sha256
from io import BytesIO

from pypdf import PdfWriter

from .helpers import upload


def pdf(name="原文", count=2):
    out = BytesIO()
    writer = PdfWriter()
    for _ in range(count):
        writer.add_blank_page(500, 800)
    writer.add_metadata({"/Title": name, "/Author": "Zhou"})
    writer.write(out)
    return out.getvalue()


def test_pdf_import_annotations_and_versions(client):
    original = pdf()
    files = {"file": ("article.pdf", original, "application/pdf")}
    response = client.post("/api/papers/import", files=files)
    assert response.status_code == 201, response.text
    paper = response.json()
    assert paper["authors"] == ["Zhou"] and paper["title"] == "原文" and paper["page_count"] == 2
    assert paper["sha256"] == sha256(original).hexdigest()
    assert client.post("/api/papers/import", files=files).json()["duplicate"]
    assert len(client.get("/api/papers").json()) == 1
    assert client.get("/api/papers/1/pdf").content == original
    assert client.patch("/api/papers/1", json={"page": 3}).status_code == 422
    assert client.patch("/api/papers/1", json={"page": 2, "notes": "阅读笔记"}).json()["page"] == 2
    a = client.post(
        "/api/papers/1/annotations",
        json={"page": 2, "rects": [[0.1, 0.4, 0.2, 0.1]], "text": "备注"},
    )
    assert a.status_code == 201 and a.json()["version_id"] == paper["version_id"]
    assert client.patch("/api/annotations/1", json={"text": "修正"}).json()["text"] == "修正"
    updated = client.post(
        "/api/papers/1/versions", files={"file": ("v2.pdf", pdf("新版", 1))}
    ).json()
    assert updated["version_id"] != paper["version_id"] and updated["page_count"] == 1
    assert client.get("/api/papers/1/annotations").json() == []
    assert client.get("/api/papers/1/annotations?version_id=1").json()[0]["text"] == "修正"
    assert client.get("/api/papers/1/pdf?version_id=1").content == original
    assert client.patch("/api/annotations/1", json={"version_id": 2}).status_code == 409
    assert client.patch("/api/papers/1", json={"version_id": 1}).json()["page_count"] == 2
    assert client.get("/api/papers/1").json()["notes"] == "阅读笔记"
    assert client.delete("/api/annotations/1").status_code == 204


def test_links_trash_and_download(client):
    upload(client, b"epoch,ap\n1,0.3")
    for path in ["projects", "folders", "tags"]:
        assert client.post("/api/" + path, json={"name": "研究"}).status_code == 201
    body = {
        "title": "CSV",
        "authors": ["测试"],
        "project_ids": [1],
        "folder_ids": [1],
        "tag_ids": [1],
        "run_ids": [1],
    }
    assert client.post("/api/papers", json=body).status_code == 201
    assert client.get("/api/projects/1").json()["paper_ids"] == [1]
    assert (
        len(client.get("/api/papers?q=csv&project_id=1&tag_id=1&folder_id=1&run_id=1").json()) == 1
    )
    assert client.get("/api/papers?tag_id=2").json() == []
    for _ in range(2):
        file = client.post("/api/papers/1/attachments", files={"file": ("附件.txt", b"123")}).json()
        assert file["id"] == 1
    assert len(client.get("/api/papers/1").json()["attachments"]) == 1
    assert client.get("/api/attachments/1").content == b"123"
    assert client.delete("/api/papers/1?permanent=true").status_code == 409
    assert client.delete("/api/papers/1").status_code == 204
    assert client.get("/api/papers").json() == []
    assert client.get("/api/papers?trash=true").json()[0]["title"] == "CSV"
    assert client.post("/api/papers/1/restore").json()["title"] == "CSV"
    assert client.delete("/api/papers/1").status_code == 204
    assert client.delete("/api/papers/1?permanent=true").status_code == 204
    assert client.get("/api/attachments/1").status_code == 404
    assert client.get("/api/projects/1").json()["paper_ids"] == []
    assert client.get("/api/runs/1").status_code == 200


def test_invalid_pdfs_and_cross_paper_version(client):
    for bad in [b"", b"not a PDF", b"%PDF-invalid"]:
        assert (
            client.post("/api/papers/import", files={"file": ("bad.pdf", bad)}).status_code == 422
        )
    assert client.get("/api/papers").json() == []
    assert client.post("/api/papers/import", files={"file": ("a.pdf", pdf())}).status_code == 201
    client.post("/api/papers", json={"title": "其他"})
    assert client.get("/api/papers/2/pdf?version_id=1").status_code == 404
    assert client.post("/api/papers/2/annotations", json={"version_id": 1}).status_code == 404
