"""Reconnect a project on a clean client, then migrate it without copying browser state."""

from contextlib import contextmanager
from hashlib import sha256

from fastapi.testclient import TestClient

from researchflow.main import create_app

from .helpers import METRIC, upload
from .parallel_pdf import paper
from .test_annotation_library import mark, tag
from .test_backup_import import BACKUPS
from .test_backup_transfer import restore, send_file, transfer
from .test_document_history import plot_with_sources
from .test_project_home import create, linked

PAPER = "/api/papers/1"
REPORT = "/api/documents/2"
PROGRESS = "/api/projects/reading/1/1"
NOTE = "/api/documents/sources/notes/1/1"
QUOTE = "Summary page A"
PAPER_LINK = "/reader/1?version=1&page=2&annotation=1"


def training_csv(key):
    return f"epoch,{METRIC}\r\n1,0.41\r\n2,\r\n\r\n3,0.6{key}0\r\n".encode()


def library(client):
    create(client, "papers", title="Synthetic journal", project_ids=[1])
    for revision in ("A", "B"):
        files = {"file": (f"{revision}.pdf", paper(revision=revision))}
        assert client.post(PAPER + "/versions", files=files).status_code == 201
        if revision == "A":
            mark(
                client,
                1,
                page=2,
                quote=QUOTE,
                text="核对首版",
                tag_ids=[tag(client)],
                rects=[[0.06, 0.10, 0.17, 0.02]],
            )
    assert client.put(PROGRESS, json={"page": 2}).is_success
    create(
        client, "documents", kind="note", project_id=1, title="实验记录", body="记录：独立验证集"
    )
    original = client.get(NOTE).json()
    selection = {"start": 3, "end": 8, "sha256": original["sha256"]}
    citation = client.post(NOTE, json=selection).json()
    assert citation["text"] == "独立验证集"
    note = client.get("/api/documents/1").json()
    assert client.put("/api/documents/1", json=note | {"body": "更新稿"}).is_success
    return citation


def report(client, citation):
    for key in (1, 2):
        result = upload(
            client,
            training_csv(key),
            name=f"Trial {key}",
            seed=str(key),
            dataset="Synthetic",
            evaluation="固定划分",
        )
        assert result.status_code == 201, result.text
        assert linked(client, "runs", key)["changed"]
    plot, image = plot_with_sources(client, METRIC)
    assert linked(client, "plots", plot["id"])["changed"]
    evidence = [
        {"kind": "paper", "id": 1, "path": PAPER_LINK, "label": "初版批注", "text": QUOTE},
        citation,
        {
            "kind": "plot",
            "id": plot["id"],
            "path": "/plots?saved=1",
            "label": "曲线",
            "text": METRIC,
        },
    ]
    body = f"初版批注 [1]，独立验证集 [2]。\n\n![曲线](rf-image:{image['id']})"
    create(
        client,
        "documents",
        title="复核报告",
        kind="report",
        project_id=1,
        papers=[1],
        runs=[1, 2],
        evidence=evidence,
        body=body,
    )
    draft = client.get(REPORT).json()
    assert client.put(REPORT, json=draft | {"body": body + "\n\n二次复核"}).json()["version"] == 2


def check_library(client, sources):
    assert client.get(PROGRESS).json()["page"] == 2
    (item,) = client.get("/api/annotations?project_id=1&tag_id=1").json()["items"]
    assert (item["id"], item["version_id"], item["page"], item["quote"]) == (1, 1, 2, QUOTE)
    assert (item["text"], item["current_version_id"]) == ("核对首版", 2)
    revisions = (sources["cited_versions"][0], sources["papers"][0])
    for key, record in enumerate(revisions, 1):
        content = client.get(PAPER + f"/pdf?version_id={key}").content
        assert content == paper(revision="AB"[key - 1])
        assert sha256(content).hexdigest() == record["sha256"]


def check_chart(client, sources):
    plot = client.get("/api/plots/saved/1").json()
    assert sources["plots"][0]["sources"] == plot["sources"]
    image = client.get("/api/figures/1").content
    assert image.startswith(b"\x89PNG")
    assert image == client.get("/api/plots/saved/1/image").content
    assert sha256(image).hexdigest() == sources["images"][0]["sha256"]
    for key, run in enumerate(sources["runs"], 1):
        path = f"/api/runs/{key}"
        assert client.get(path + "/original").content == training_csv(key)
        assert client.get(path).json()["rows"][1]["values"][METRIC] is None
        source = client.get(path + "/source", params={"epoch": 3, "metric": METRIC}).json()
        assert (source["line"], source["column"], source["raw_value"]) == (5, 2, f"0.6{key}0")
        digest = sha256(training_csv(key)).hexdigest()
        assert source["sha256"] == run["sha256"] == plot["sources"][key - 1]["sha256"] == digest
        assert (run["id"], run["seed"], run["evaluation"]) == (key, key, "固定划分")


def verify(client):
    home = client.get("/api/projects/1/home").json()
    assert home["project"]["name"] == "合成复现项目"
    assert home["counts"] == dict(papers=1, notes=1, runs=2, plots=1, reports=1, jobs=0)
    checksums = []
    for number in (1, 2):
        path = REPORT + f"/versions/{number}"
        payload = client.get(path + "/export?format=json")
        digest = sha256(payload.content).hexdigest()
        assert digest == client.get(path).json()["sha256"]
        checksums.append(digest)
    assert checksums[0] != checksums[1]
    snapshot = client.get(REPORT + "/versions/1").json()
    ref, citation, chart = snapshot["document"]["evidence"]
    assert ref["path"] == PAPER_LINK and chart["path"] == "/plots?saved=1"
    assert client.get("/api/documents/1").json()["body"] == "更新稿"
    assert client.get(REPORT).json()["body"] == snapshot["document"]["body"] + "\n\n二次复核"
    note = client.get(NOTE).json()
    assert note["sha256"] == citation["sha256"]
    assert note["body"][citation["start"] : citation["end"]] == citation["text"] == "独立验证集"
    sources = snapshot["sources"]
    assert len(sources["runs"]) == 2
    check_library(client, sources)
    check_chart(client, sources)
    return checksums


def journey(workspace):
    with workspace("original") as client:
        create(client, "projects", name="合成复现项目")
        report(client, library(client))
        expected = verify(client)
        saved = BACKUPS + "/" + client.post(BACKUPS).json()["name"]
        digest = sha256(client.get(saved).content).hexdigest()
    with workspace("original") as client:
        assert verify(client) == expected
        archive = client.get(saved).content
        assert sha256(archive).hexdigest() == digest
    with workspace("destination") as client:
        assert client.get(saved).status_code == 404
        create(client, "projects", name="新机器的原项目")
        path = transfer(client, archive)
        send_file(client, path, archive)
        info = client.post(path + "/preview").json()
        assert info["sha256"] == digest
        assert info["counts"] == dict(projects=1, papers=1, notes=1, runs=2, reports=1)
        assert client.get("/api/projects/1").json()["name"] == "新机器的原项目"
        result = restore(client, path, info["sha256"])
        assert result.is_success, result.text
        previous = result.json()["previous"]["name"]
        assert verify(client) == expected
    with workspace("destination") as client:
        assert verify(client) == expected
        redo = client.post(f"{BACKUPS}/{previous}/restore").json()["previous"]["name"]
        assert client.get("/api/projects/1").json()["name"] == "新机器的原项目"
        assert client.get("/api/runs").json() == []
        assert client.post(f"{BACKUPS}/{redo}/restore").is_success
        assert verify(client) == expected


def test_workspace_journey(database, monkeypatch):
    @contextmanager
    def workspace(device):
        path = database.parent / device / database.name
        monkeypatch.setenv("RESEARCHFLOW_DB", str(path))
        with TestClient(create_app()) as client:
            yield client

    journey(workspace)
