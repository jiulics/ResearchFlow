"""Cross-module checks with isolated synthetic data."""

from io import BytesIO
from zipfile import ZipFile

from PIL import Image
from pypdf import PdfReader

from researchflow.store import database as open_db


def test_plans_theme_and_archive(client, sample_runs):
    prefs = {"theme": "dark", "collapsed": True}
    assert client.put("/api/planning/preferences", json=prefs).json() == prefs
    assert client.get("/api/planning/preferences").json() == prefs
    project = client.post("/api/projects", json={"name": "果园", "run_ids": [1, 2]}).json()
    task = client.post(
        "/api/planning/tasks",
        json={
            "title": "对比训练",
            "due": "2027-02-10",
            "project_id": project["id"],
            "stage": "分析",
        },
    ).json()
    assert client.get("/api/planning/tasks").json()[0]["project"] == "果园"
    assert client.put("/api/planning/tasks/1", json={**task, "done": True}).is_success
    assert client.get("/api/planning/tasks").json()[0]["done"]
    assert client.delete("/api/planning/tasks/1").is_success
    path = "/api/experiment-details"
    payload = {"link_seed": 43, "resampling_seed": 44, "fold": 2, "parameters": {"lr": 0.003}}
    assert client.put(path + "/1", json=payload).is_success
    assert client.get(path).json()["1"]["parameters"] == payload["parameters"]
    question = {"runs": [1, 2], "metric": sample_runs[0]["metrics"][0]}
    ranked = client.post(path + "/ranking", json=question).json()
    assert ranked[0]["value"] >= ranked[1]["value"]
    assert ranked[0]["source"]["sha256"] == sample_runs[ranked[0]["id"] - 1]["sha256"]
    missing = client.post(
        path + "/ranking", json={**question, "mode": "epoch", "epoch": 5000}
    ).json()
    assert all(r["value"] is None for r in missing)


def test_figure_deduplication_and_export(client):
    stream = BytesIO()
    Image.new("RGB", (90, 40), "blue").save(stream, format="PNG")
    content = stream.getvalue()
    files = {"file": ("fig.png", content)}
    for _ in range(2):
        assert client.post("/api/figures", files=files).json()["id"] == 1
    assert client.get("/api/figures/1").content == content
    assert client.post("/api/figures", files={"file": ("test.png", b"bad")}).status_code == 422
    payload = {"title": "合成图表", "kind": "report", "body": "## 结果\n\n![图 1](rf-image:1)"}
    key = client.post("/api/documents", json=payload).json()["id"]

    def export(ext):
        return client.get(f"/api/documents/{key}/export?format={ext}").content

    assert "data:image/png;base64," in export("md").decode()
    with ZipFile(BytesIO(export("docx"))) as word:
        assert any(name.startswith("word/media/") for name in word.namelist())
    assert len(PdfReader(BytesIO(export("pdf"))).pages[0].images) == 1


def test_resource_schema_and_backup(client):
    with open_db() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] >= 4
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        assert {
            "plans",
            "analyses",
            "documents",
            "paper_merges",
            "saved_plots",
            "server_samples",
        } <= tables
