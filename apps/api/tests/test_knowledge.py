"""Exercise offline retrieval, source preservation and editable document export."""

from io import BytesIO

from docx import Document
from pypdf import PdfReader

from researchflow.services import model

from .test_translation import paper


def test_report_roundtrip(client):
    body = {"kind": "note", "title": "组会记录", "body": "## 分析\n\n训练与验证"}
    item = client.post("/api/documents", json=body).json()
    path = "/api/documents/" + str(item["id"])
    assert client.get(path).json()["body"] == body["body"]
    updated = client.put(
        path, json={**body, "kind": "report", "evidence": [{"label": "图一", "text": "合成数据"}]}
    )
    assert updated.json()["kind"] == "report"
    assert "合成数据" in client.get(path + "/export?format=md").text
    pdf = client.get(path + "/export?format=pdf")
    assert len(PdfReader(BytesIO(pdf.content)).pages) == 1
    word = Document(BytesIO(client.get(path + "/export?format=docx").content))
    assert "合成数据" in word.paragraphs[-1].text
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404


def test_offline_evidence_and_opt_in(client, sample_runs, monkeypatch):
    paper(client)
    requests = []

    def fake(system, prompt, cfg):
        requests.append(prompt)
        return "参见 [1]"

    monkeypatch.setattr(model, "complete", fake)
    request = {"question": "Precision", "papers": [1]}
    local = client.post("/api/assistant", json=request).json()
    assert not requests
    assert local["evidence"][0]["path"].endswith("page=2")
    run = client.post("/api/assistant", json={"question": "对比", "runs": [1, 2]}).json()
    assert len(run["evidence"]) == 2
    assert sample_runs[0]["sha256"] in run["evidence"][0]["text"]
    assert "epoch" in run["answer"]
    response = client.post("/api/assistant", json={**request, "generate": True}).json()
    assert response["answer"] == "参见 [1]" and len(requests) == 1
    assert "Precision rises" in requests[0] and "SHA-256" not in requests[0]
    assert len(client.get("/api/assistant").json()) == 3
