"""Demo requests may edit their private copy, never the user's active workspace."""

from concurrent.futures import ThreadPoolExecutor
from io import BytesIO
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import ZipFile

from researchflow.example.session import HEADER
from researchflow.services import model

from .helpers import EXAMPLES

LOGS = {
    name: (EXAMPLES / name / "results.csv").read_text("utf-8") for name in ("augment", "baseline")
}


def start(client):
    response = client.post("/api/example", json=LOGS)
    assert response.status_code == 201, response.text
    return {HEADER: response.json()["id"]}


def test_no_personal_db_or_model_calls(client, database, monkeypatch):
    def unexpected(*args, **kwargs):
        raise AssertionError("Example should run offline")

    monkeypatch.setattr(model, "complete", unexpected)
    head = start(client)
    links = client.get("/api/example", headers=head).json()
    params = parse_qs(urlsplit(links["reader"]).query)
    assert params["paragraph"] == ["6"]
    assert len(client.get("/api/runs", headers=head).json()) == 2
    (translated,) = client.get("/api/reading/1/1/translations", headers=head).json()
    assert "验证集划分" in translated["translated"]
    note = client.get(f"/api/documents/{links['note']}", headers=head).json()
    assert note["evidence"][0]["path"] == links["reader"]
    report = client.get(f"/api/documents/{links['report']}", headers=head).json()
    assert "0.1166" in report["body"]
    assert all(item["path"] for item in report["evidence"])
    assert report["evidence"][-1]["path"] == f"/plots?saved={links['plot']}"
    assert "rf-image:" in report["body"]
    assert len(client.get("/api/planning/tasks", headers=head).json()) == 3
    image = client.get(f"/api/plots/saved/{links['plot']}/image", headers=head)
    assert image.content.startswith(b"\x89PNG")
    with ZipFile(
        BytesIO(
            client.get(f"/api/documents/{links['report']}/export?format=docx", headers=head).content
        )
    ) as archive:
        (embedded,) = [name for name in archive.namelist() if name.startswith("word/media/")]
        assert archive.read(embedded) == image.content
    assert client.get("/api/assistant", headers=head).json()[0]["model"] == "本地检索与指标计算"
    assert not database.exists()


def test_concurrent_sessions_exit_and_personal_data(client):
    client.post("/api/projects", json={"name": "My project"})
    first = start(client)
    second = start(client)
    path = Path(client.app.state.examples.open[first[HEADER]].path)
    assert client.patch("/api/projects/1", json={"name": "Edited"}, headers=first).is_success

    def get_name(headers):
        return client.get("/api/projects/1", headers=headers).json()["name"]

    with ThreadPoolExecutor(max_workers=3) as pool:
        values = list(pool.map(get_name, [first, second, {}] * 4))
    assert values == ["Edited", "果园目标检测 · 合成示例", "My project"] * 4
    assert client.delete("/api/example", headers=first).status_code == 204
    assert not path.exists()
    assert client.get("/api/projects", headers=first).status_code == 410
    assert get_name({}) == "My project"
    assert get_name(second) == "果园目标检测 · 合成示例"


def test_nonfixture_rejected_and_example_actions_stay_local(client, database):
    fake = LOGS | {"augment": "epoch,ap\n1,0.2"}
    assert client.post("/api/example", json=fake).status_code == 422
    assert not client.app.state.examples.open
    head = start(client)
    for path in (
        "/api/backups",
        "/api/servers",
        "/api/reading/1/1/translate",
        "/api/updates/check",
    ):
        assert client.post(path, json={}, headers=head).status_code == 409
    assert client.put("/api/model", headers=head, json={}).status_code == 409
    assert client.get("/api/bibliography/lookup?q=demo", headers=head).status_code == 409
    assert not database.exists()
