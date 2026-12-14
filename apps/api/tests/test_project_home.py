"""Project cards, version progress and explicit resource links on a disposable SQLite file."""

import json

from researchflow.store import database

from .test_library import pdf

BASE = "/api/projects"


def create(client, collection, **data):
    result = client.post("/api/" + collection, json=data)
    assert result.is_success, result.text
    return result.json()["id"]


def get(client, path, **query):
    result = client.get(BASE + path, params=query)
    assert result.status_code == 200, result.text
    return result.json()


def linked(client, kind, key, link=True):
    result = client.put(BASE + "/1/resources/" + kind, json={"id": key, "linked": link})
    assert result.status_code == 200, result.text
    return result.json()


def test_reading_tracks_versions_not_metadata_and_excludes_trash(client):
    project = create(client, "projects", name="Reading")
    paper = create(client, "papers", title="Article", project_ids=[project])
    other = create(client, "papers", title="Unrelated")
    for i in (1, 2):
        result = client.post(
            f"/api/papers/{paper}/versions", files={"file": (f"v{i}.pdf", pdf(str(i), 3))}
        )
        assert result.status_code == 201
    assert get(client, "/overview")["reading"] == []
    assert get(client, "/reading/1/1") == {"page": None, "updated_at": None}
    position = BASE + "/reading/1/"
    assert client.put(position + "2", json={"page": 4}).status_code == 422
    assert client.put(BASE + f"/reading/{other}/1", json={"page": 1}).status_code == 404
    assert client.put(position + "2", json={"page": 3}).is_success
    assert client.put(position + "1", json={"page": 2}).is_success
    client.patch(f"/api/papers/{other}", json={"favorite": True})
    item = client.get("/api/papers/1").json()
    assert item["page"] == 3 and item["version_id"] == 2 and item["status"] == "reading"
    latest = get(client, "/1/home")["reading"]
    assert latest == get(client, "/overview")["reading"] and len(latest) == 1
    assert latest[0]["version_id"] == 1 and latest[0]["current_id"] == 2 and latest[0]["page"] == 2
    assert get(client, "/reading/1/2")["page"] == 3
    client.patch("/api/papers/1", json={"status": "read"})
    assert client.put(position + "2", json={"page": 1}).is_success
    assert client.get("/api/papers/1").json()["status"] == "read"
    client.delete("/api/papers/1")
    assert get(client, "/1/home")["reading"] == []
    assert get(client, "/catalog")["items"][0]["paper_count"] == 0
    assert client.put(position + "2", json={"page": 2}).status_code == 404


def test_resource_picker_and_project_index_are_paged_and_scoped(client):
    project = create(client, "projects", name="Target")
    for i in range(13):
        create(client, "projects", name="Unrelated " + str(i))
    items = [{"title": f"Book {i}", "abstract": "hidden" * 1000} for i in range(55)]
    response = client.post(
        "/api/bibliography/import?summary=true",
        data={"project_id": project},
        files={"file": ("papers.json", json.dumps(items).encode())},
    )
    assert response.status_code == 201
    index = get(client, "/catalog", page=2)
    assert index["total"] == 14 and len(index["items"]) == 2
    card = get(client, "/catalog", q="TARGET")["items"][0]
    assert card["paper_count"] == 55 and "paper_ids" not in card
    records = get(client, "/resources/papers", project_id=project, page=2)
    assert records["total"] == 55 and len(records["items"]) == 8
    assert "hidden" not in str(records)
    assert get(client, "/overview")["stats"]["papers"] == 55
    assert get(client, "/resources/papers", project_id=project, scope="available")["total"] == 0
    assert linked(client, "papers", 3, False)["changed"]
    assert not linked(client, "papers", 3, False)["changed"]
    assert (
        get(client, "/resources/papers", project_id=project, scope="available")["items"][0]["id"]
        == 3
    )
    assert linked(client, "papers", 3)["changed"]
    assert client.get(BASE + "/resources/papers").status_code == 422


def seed_jobs_and_plots():
    with database() as db:
        db.execute(
            "INSERT INTO servers(name,host,username,port) VALUES ('Lab','test.invalid','demo',22)"
        )
        for key, state in (("job1", "unknown"), ("job2", "running"), ("job3", "succeeded")):
            db.execute(
                """INSERT INTO training_jobs
              (id,server_id,name,template,argv,files,directory,state,created_at,updated_at)
              VALUES (?,1,'Same title','python','["python3","-u","train.py"]','{"train.py":"hash"}',
                'not-shared',?,'2026-02-03','2026-02-03')""",
                (key, state),
            )
        db.execute("""INSERT INTO saved_plots(name,version,created_at,metric,config,sources,image)
             VALUES ('Chart',2,'2026-02-03','score','{}','[]',X'1234')""")
        db.execute("INSERT INTO remote_results VALUES (1,'job2','relative.csv')")


def test_job_and_chart_links_are_explicit_local_and_reversible(client, sample_runs):
    create(client, "projects", name="Same title")
    seed_jobs_and_plots()
    assert get(client, "/1/home")["jobs"] == []
    assert get(client, "/overview")["jobs"][0]["state"] == "running"
    for job in ("job1", "job3"):
        assert linked(client, "jobs", job)["changed"]
    assert linked(client, "runs", 1)["changed"]
    assert linked(client, "plots", 1)["changed"]
    state = get(client, "/1/home")
    assert state["counts"]["jobs"] == 2
    assert [job["id"] for job in state["jobs"]] == ["job1"]
    assert state["jobs"][0]["state"] == "unknown"
    assert "not-shared" not in str(state) and "argv" not in str(state)
    plots = get(client, "/resources/plots", project_id=1)["items"]
    assert plots == [
        {"id": 1, "name": "Chart", "metric": "score", "version": 2, "created_at": "2026-02-03"}
    ]
    items = get(client, "/resources/jobs", project_id=1, scope="available")["items"]
    assert items[0]["id"] == "job2" and items[0]["result_count"] == 1
    assert linked(client, "jobs", "job1", False)["changed"]
    assert get(client, "/1/home")["jobs"] == []
    assert client.get(BASE + "/resources/jobs?scope=all").json()["total"] == 3
    assert (
        client.put(BASE + "/1/resources/jobs", json={"id": "missing", "linked": True}).status_code
        == 404
    )
    client.delete(BASE + "/1")
    assert client.get(BASE + "/1/home").status_code == 404
    client.post(BASE + "/1/restore")
    assert get(client, "/1/home")["counts"]["plots"] == 1


def test_task_progress_notes_and_reports_are_isolated(client):
    for i in [1, 2]:
        create(client, "projects", name=f"Project {i}")
        for kind in ("note", "report"):
            create(
                client, "documents", kind=kind, title=f"{kind} {i}", project_id=i, body="not-shared"
            )
    for i in range(10):
        create(
            client, "planning/tasks", title=f"Todo {i}", project_id=1 if i < 9 else 2, done=i < 2
        )
    summary = get(client, "/1/home")
    assert summary["project"]["completed"] == 2 and summary["project"]["tasks"] == 9
    assert summary["counts"]["notes"] == summary["counts"]["reports"] == 1
    tasks = get(client, "/tasks", project_id=1, page=2)
    assert tasks["completed"] == 2 and tasks["total"] == 9 and len(tasks["items"]) == 3
    assert get(client, "/tasks")["total"] == 10
    notes = get(client, "/resources/notes", project_id=1)
    assert notes["items"][0]["name"] == "note 1" and "not-shared" not in str(notes)
    assert client.get(BASE + "/resources/reports?scope=all").status_code == 422
