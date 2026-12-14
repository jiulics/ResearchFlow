"""Paragraph layout, scientific notation, page correction and legacy translation memory."""

from io import BytesIO

from pypdf import PdfReader

from researchflow.services import model

from .parallel_pdf import paper
from .test_translation import wait


def upload(client):
    item = client.post("/api/papers/import", files={"file": ("two.pdf", paper())}).json()
    return f"/api/reading/{item['id']}/{item['version_id']}"


def test_paragraph_geometry_and_version(client):
    base = upload(client)
    page = client.get(base + "/paragraphs/1").json()
    assert (page["layout"], page["page"], page["version_id"]) == ("double", 1, 1)
    items = page["items"]
    assert [item["column"] for item in items] == ["body"] + ["left"] * 3 + ["right"] * 3
    assert items[1]["original"] == "Left opening for revision A continues on the next line."
    assert len(items[1]["rects"]) == 2
    assert items[1]["rects"][0][0] < 0.3 and items[4]["rects"][0][0] > 0.5
    assert all(
        0 <= x < x + w <= 1 and 0 <= y < y + h <= 1 for p in items for x, y, w, h in p["rects"]
    )
    assert client.get(base + "/paragraphs/3").status_code == 422
    client.post("/api/papers/1/versions", files={"file": ("two.pdf", paper(revision="B"))})
    assert "revision A" in client.get(base + "/paragraphs/1").text
    assert "revision B" in client.get("/api/reading/1/2/paragraphs/1").text
    client.put(base + "/pages/2", json={"body": "OCR first\n\nOCR next"})
    ocr = client.get(base + "/paragraphs/2").json()
    assert ocr["layout"] == "ocr" and len(ocr["items"]) == 2
    assert ocr["items"][0]["rects"] == []


def test_markers_corrections_cache_and_exports(client, monkeypatch):
    base = upload(client)
    calls = []

    def translate(system, prompt, cfg):
        calls.append(prompt)
        return "译文 " + prompt

    monkeypatch.setattr(model, "complete", translate)
    for _ in range(2):
        job = client.post(base + "/translate", json={"page": 1, "paragraphs": True}).json()
        wait(client, job["id"])
    assert len(calls) == 7
    assert "Accuracy was ⟦1⟧ ⟦2⟧." in calls
    assert "Result ⟦1⟧ ⟦2⟧." in calls
    row = client.get(base + "/translations").json()[0]
    assert len(row["translated"].split("\n\n")) == 7
    assert "$E=mc^2$ (3)" in row["translated"] and "93.5% [12]" in row["translated"]
    edit = row | {"translated": row["translated"].replace("译文", "校订")}
    assert client.put(base + "/translations/1", json=edit).is_success
    assert client.get(base + "/translations").json()[0]["translated"] == edit["translated"]
    job = client.post(base + "/translate", json={"page": 1, "all_pages": True}).json()
    wait(client, job["id"])
    assert len(calls) == 8 and calls[-1] == "Summary page A"
    assert "校订" in client.get(base + "/export?format=md").text
    pdf = PdfReader(BytesIO(client.get(base + "/export?format=paired").content))
    assert "Accuracy was 93.5%" in pdf.pages[0].extract_text()
    assert "校订" in pdf.pages[1].extract_text()


def test_legacy_text_is_never_overwritten_on_read_or_partial_failure(client, monkeypatch):
    base = upload(client)
    monkeypatch.setattr(model, "complete", lambda *_: "旧译文")
    job = client.post(base + "/translate", json={"page": 1}).json()
    wait(client, job["id"])
    assert client.get(base + "/paragraphs/1").is_success
    calls = iter(["开头", ""])
    monkeypatch.setattr(model, "complete", lambda *_: next(calls))
    job = client.post(base + "/translate", json={"page": 1, "paragraphs": True}).json()
    wait(client, job["id"], state="failed")
    assert client.get(base + "/translations").json()[0]["translated"] == "旧译文"
