"""Immutable report and note revisions, including captured sources and archive formats."""

from hashlib import sha256
from io import BytesIO

import pytest
from docx import Document
from pypdf import PdfReader

from researchflow.migrations.snapshots import inspect
from researchflow.store import database

from .test_translation import paper

DOCS = "/api/documents"
PATH = DOCS + "/1"
HISTORY = PATH + "/versions"
FIRST = HISTORY + "/1"
DRAFT = {"kind": "note", "title": "第一版", "body": "First draft"}


@pytest.mark.parametrize("kind", ["note", "report"])
def test_revisions_and_conflicts(client, kind):
    first = client.post(DOCS, json=DRAFT | {"kind": kind}).json()
    assert first["version"] == 1
    assert client.put(PATH, json=first).json()["version"] == 1
    second = client.put(PATH, json=first | {"body": "Second", "title": "第二版"}).json()
    assert second["version"] == 2
    assert client.get(DOCS).json() == [second]
    assert client.put(PATH, json=first).status_code == 409
    assert client.delete(PATH + "?expected_version=1").status_code == 409
    assert client.get(PATH).json() == second
    assert client.post(FIRST + "/restore", json={"expected_version": 1}).status_code == 409
    assert client.post(FIRST + "/restore", json={}).status_code == 422
    assert client.get(HISTORY + "/3").status_code == 404
    assert client.post(HISTORY + "/3/restore", json={"expected_version": 2}).status_code == 404
    assert client.get(PATH).json() == second
    restored = client.post(FIRST + "/restore", json={"expected_version": 2}).json()
    assert restored["version"] == 3 and restored["body"] == first["body"]
    assert client.put(PATH, json=restored).json()["version"] == 3
    assert client.get(HISTORY + "/2").json()["document"]["body"] == second["body"]
    latest, changed, initial = client.get(HISTORY).json()
    assert [latest["version"], changed["version"], initial["version"]] == [3, 2, 1]
    assert latest["source_version"] == 1
    assert latest["sha256"] == initial["sha256"] != changed["sha256"]
    assert "document" not in latest
    assert client.post(DOCS, json=DRAFT).json()["id"] == 2
    assert client.get(DOCS + "/2/versions/2").status_code == 404
    assert client.delete(PATH).status_code == 204
    assert client.get(HISTORY).status_code == 404
    assert client.get(FIRST).status_code == 404
    assert client.get(DOCS + "/2/versions/1").is_success


def test_before_upgrade_and_link_changes(client):
    with database() as db:
        db.execute("INSERT INTO documents(kind,title,body) VALUES('note','旧记录','legacy')")
    assert client.get(FIRST).json()["document"]["body"] == "legacy"
    with database() as db:
        db.execute("UPDATE documents SET papers='[22]' WHERE id=1")
    assert client.put(PATH, json=DRAFT | {"version": 1}).status_code == 409
    current = client.get(PATH).json()
    assert current["version"] == 2
    assert client.get(HISTORY + "/2").json()["sources"]["papers"] == [{"id": 22, "missing": True}]
    assert client.put(PATH, json=DRAFT).json()["version"] == 3
    assert client.get(FIRST).json()["document"]["papers"] == []


def test_corrupted_snapshot_blocks_restore_and_archive(client):
    client.post(DOCS, json=DRAFT)
    second = client.put(PATH, json=DRAFT | {"body": "Second"}).json()
    with database() as db:
        db.execute("UPDATE document_versions SET snapshot='{}' WHERE version=1")
        with pytest.raises(ValueError, match="第 1 版"):
            inspect(db)
    assert client.get(FIRST).status_code == 409
    assert client.get(FIRST + "/export?format=json").status_code == 409
    assert client.post(FIRST + "/restore", json={"expected_version": 2}).status_code == 409
    assert client.get(PATH).json() == second


def plot_with_sources(client, metric):
    config = {"series": [{"id": 1}, {"id": 2}], "metric": metric, "dpi": 150}
    plot = client.post("/api/plots/saved", json={"name": "训练曲线", "config": config}).json()
    image = client.get(f"/api/plots/saved/{plot['id']}/image").content
    figure = client.post("/api/figures", files={"file": ("plot.png", image)}).json()
    return plot, figure


def test_frozen_sources_survive_edits_and_deletion(client, sample_runs):
    paper(client)
    client.post("/api/projects", json={"name": "复现项目"})
    client.post("/api/tags", json={"name": "组会"})
    client.put("/api/experiment-details/2", json={"link_seed": 0, "resampling_seed": 44})
    plot, figure = plot_with_sources(client, sample_runs[0]["metrics"][0])
    refs = [
        {"kind": "plot", "id": plot["id"], "label": plot["name"], "text": "Synthetic curve"},
        {"kind": "paper", "id": 1, "path": "/reader/1?version=1&page=2"},
    ]
    draft = {
        "kind": "report",
        "title": "实验报告",
        "body": f"Results\n\n![图一](rf-image:{figure['id']})",
        "project_id": 1,
        "tags": [1],
        "papers": [1],
        "runs": [1],
        "evidence": refs,
    }
    assert client.post(DOCS, json=draft).status_code == 201
    first = client.get(FIRST).json()
    sources = first["sources"]
    assert sources["tags"][0]["name"] == "组会"
    assert sources["project"]["name"] == "复现项目"
    assert sources["papers"][0]["title"] == "ResearchFlow Test"
    assert sources["cited_versions"][0]["sha256"] == sources["papers"][0]["sha256"]
    assert sources["plots"][0]["config"] == plot["config"]
    assert sources["runs"][1]["metadata"]["link_seed"] == 0
    assert sources["runs"][1]["seed"] == 42
    assert sources["runs"][0]["sha256"] == sample_runs[0]["sha256"]
    assert sources["images"][0]["sha256"] == figure["sha256"]
    assert client.patch("/api/papers/1", json={"title": "新标题"}).is_success
    assert client.delete("/api/runs/2").is_success
    assert client.put(PATH, json=draft | {"body": "Replacement"}).json()["version"] == 2
    assert client.get(FIRST).json() == first
    assert client.post(FIRST + "/restore", json={"expected_version": 2}).is_success
    assert client.get(HISTORY + "/3").json()["sources"] == sources


def test_archive_checksums_and_images(client, sample_runs):
    _, figure = plot_with_sources(client, sample_runs[0]["metrics"][0])
    draft = DRAFT | {
        "body": f"Published\n\n![图表](rf-image:{figure['id']})",
        "evidence": [{"label": "图一", "text": "Source excerpt"}],
    }
    client.post(DOCS, json=draft)
    client.put(PATH, json=DRAFT)
    export = FIRST + "/export?format="
    payload = client.get(export + "json")
    assert sha256(payload.content).hexdigest() == client.get(FIRST).json()["sha256"]
    assert payload.json()["document"]["evidence"] == draft["evidence"]
    md = client.get(export + "md").text
    assert "data:image/png;base64," in md and "Published" in md and "Source excerpt" in md
    word = Document(BytesIO(client.get(export + "docx").content))
    assert len(word.inline_shapes) == 1 and "Source excerpt" in word.paragraphs[-1].text
    pdf = PdfReader(BytesIO(client.get(export + "pdf").content))
    assert len(pdf.pages[0].images) == 1
    assert client.get(PATH).json()["body"] == DRAFT["body"]
    assert len(client.get(HISTORY).json()) == 2
