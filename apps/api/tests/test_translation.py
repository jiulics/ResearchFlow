"""Contract checks for the model adapter, translation memory and file formats."""

import time
from io import BytesIO
from threading import Event

import pytest
from pypdf import PdfReader
from reportlab.pdfgen import canvas

from researchflow.services import model


def paper(client):
    stream = BytesIO()
    pdf = canvas.Canvas(stream)
    pdf.setTitle("ResearchFlow Test")
    for line in ("Experiments in the orchard", "Precision rises after training"):
        pdf.drawString(70, 700, line)
        pdf.showPage()
    pdf.save()
    item = client.post(
        "/api/papers/import", files={"file": ("example.pdf", stream.getvalue())}
    ).json()
    return f"/api/reading/{item['id']}/{item['version_id']}"


def wait(client, key, state="done"):
    for _ in range(300):
        data = client.get("/api/work/" + key).json()
        if data["state"] == state:
            return data
        if data["state"] == "failed":
            raise AssertionError(data)
        time.sleep(0.01)
    pytest.fail(f"Job never reached {state}")


def test_keyring_and_explicit_requests(client, monkeypatch):
    vault = {}

    def secret(action, key, value=None):
        if action == "read":
            return vault[key]
        if action == "delete":
            return vault.pop(key)
        vault[key] = value

    monkeypatch.setattr(model, "secret", secret)
    data = dict(url="https://models.example.org/v1", model="example", key="synthetic-only")
    response = client.put("/api/model", json=data)
    assert response.json()["key_saved"] and data["key"] not in response.text
    assert (
        client.put("/api/model", json={**data, "url": "http://example.org/v1"}).status_code == 422
    )
    assert (
        client.put(
            "/api/model", json={**data, "url": "http://localhost:1234/v1", "key": ""}
        ).status_code
        == 200
    )
    assert not vault


def test_selection_page_edit_and_export(client, monkeypatch):
    base = paper(client)
    calls = []

    def translate(system, prompt, cfg):
        calls.append(prompt)
        return "这是合成测试译文。"

    monkeypatch.setattr(model, "complete", translate)
    text = client.get(base + "/pages/1").json()
    assert text["body"] == "Experiments in the orchard"
    assert client.get(base + "/search?q=precision").json()[0]["page"] == 2
    selected = client.post(base + "/translate", json={"selection": "Precision", "page": 2})
    assert selected.json()["translated"] == "这是合成测试译文。"
    assert client.get(base + "/translations").json() == []
    for _ in range(2):
        key = client.post(base + "/translate", json={"page": 1, "all_pages": True}).json()["id"]
        assert wait(client, key)["current"] == 2
    assert len(calls) == 3
    rows = client.get(base + "/translations").json()
    edit = {**rows[0], "translated": "人工校订后的第一段。"}
    assert client.put(base + "/translations/1", json=edit).is_success
    for kind in ("txt", "md"):
        result = client.get(base + "/export?format=" + kind)
        assert text["body"] in result.text and edit["translated"] in result.text
    for kind, count in [("paired", 4), ("pdf", 2)]:
        result = client.get(base + "/export?format=" + kind)
        pages = PdfReader(BytesIO(result.content)).pages
        assert len(pages) == count
        if kind == "paired":
            assert text["body"] in pages[0].extract_text()


def test_pause_resume_cancel_and_retry(client, monkeypatch):
    base = paper(client)
    started = Event()
    release = Event()

    def busy(*_):
        started.set()
        release.wait(4)
        return "测试"

    monkeypatch.setattr(model, "complete", busy)
    key = client.post(base + "/translate", json={"page": 1, "all_pages": True}).json()["id"]
    assert started.wait(2)
    path = "/api/work/" + key
    client.post(path + "/pause")
    release.set()
    assert wait(client, key, "paused")["current"] == 1
    client.post(path + "/resume")
    assert wait(client, key)["current"] == 2
    started.clear()
    release.clear()
    key = client.post(base + "/translate", json={"page": 1, "refresh": True}).json()["id"]
    assert started.wait(2)
    client.post("/api/work/" + key + "/cancel")
    release.set()
    assert wait(client, key, "cancelled")["state"] == "cancelled"
