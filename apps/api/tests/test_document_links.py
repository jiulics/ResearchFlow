"""Citation snapshots must keep the selected note revision and expose only public job fields."""

from urllib.parse import parse_qs, urlsplit

from researchflow.store import database

from .test_project_home import create, seed_jobs_and_plots

BASE = "/api/documents/sources"


def test_cite_an_earlier_note_revision_and_keep_a_portable_excerpt(client):
    source = "📌 记录\r\n复核结论\r\n原始证据\r\n复核结论"
    key = create(client, "documents", kind="note", title="最早笔记", body=source)
    revision = client.get(f"/api/documents/{key}").json()
    change = client.put(
        f"/api/documents/{key}", json=revision | {"body": "新观点", "title": "新笔记"}
    )
    assert change.status_code == 200
    url = BASE + f"/notes/{key}/1"
    original = client.get(url)
    assert original.status_code == 200, original.text
    view = original.json()
    normalized = source.replace("\r\n", "\n")
    assert view["body"] == normalized
    assert view["title"] == "最早笔记"
    start = normalized.rindex("复核结论")
    request = {"start": start, "end": len(normalized), "sha256": view["sha256"]}
    response = client.post(url, json=request)
    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence["text"] == "复核结论"
    assert evidence["kind"] == "note" and evidence["id"] == key and evidence["version"] == 1
    assert evidence["sha256"] == view["sha256"]
    params = parse_qs(urlsplit(evidence["path"]).query)
    assert params["source"] == [str(key)] and params["start"] == [str(start)]
    assert params["version"] == ["1"] and params["end"] == [str(len(normalized))]
    assert params["sha256"] == [view["sha256"]]
    assert client.post(url, json=request | {"sha256": "a" * 64}).status_code == 409
    for fields in (
        {"start": -1},
        {"start": len(normalized)},
        {"end": start - 1},
        {"end": 9999},
        {"text": "forged"},
    ):
        assert client.post(url, json=request | fields).status_code == 422
    report = create(
        client, "documents", kind="report", title="讨论", body="结论 [1]", evidence=[evidence]
    )
    assert client.get(BASE + f"/notes/{report}/1").status_code == 404
    assert client.delete(f"/api/documents/{key}").is_success
    assert client.get(url).status_code == 404
    exported = client.get(f"/api/documents/{report}/versions/1/export?format=json").json()
    assert exported["document"]["evidence"] == [evidence]
    text = client.get(f"/api/documents/{report}/export?format=md").text
    assert "最早笔记" in text and "复核结论" in text and "新观点" not in text


def test_filter_source_titles_by_project_exclude_editor_and_bound_text(client):
    project = create(client, "projects", name="Local")
    for i in range(11):
        create(
            client,
            "documents",
            kind="note",
            title=f"Résumé {i}",
            body="摘录" * 2500,
            project_id=project,
        )
    create(client, "documents", kind="note", title="Résumé unassigned")
    response = client.get(
        BASE, params={"kind": "note", "q": "RÉSUMÉ", "project_id": project, "exclude_id": 1}
    )
    assert response.status_code == 200, response.text
    listing = response.json()
    assert listing["total"] == 10 and len(listing["items"]) == 8
    assert "摘录" not in response.text
    page = client.get(
        BASE, params={"kind": "note", "project_id": project, "exclude_id": 1, "page": 2}
    ).json()
    assert len(page["items"]) == 2 and all(item["id"] != 1 for item in page["items"])
    path = BASE + "/notes/1/1"
    digest = client.get(path).json()["sha256"]
    assert client.post(path, json={"start": 0, "end": 4001, "sha256": digest}).status_code == 422


def test_local_job_evidence_cannot_collect_commands_or_environment(client, sample_runs):
    seed_jobs_and_plots()
    project = create(client, "projects", name="Local")
    client.put(f"/api/projects/{project}/resources/jobs", json={"id": "job2", "linked": True})
    with database() as db:
        db.execute(
            """INSERT INTO training_context(job_id,data)
        VALUES ('job2',json_object('code_sha256',?,'git_commit','cafe123',
            'environment',json_object('HOME','private-directory')))""",
            ("a" * 64,),
        )
        db.execute(
            "UPDATE training_jobs SET message='private-message',updated_at='2026-02-03T12:34:56.123456+00:00' WHERE id='job2'"
        )
        db.execute("UPDATE training_jobs SET server_id=NULL WHERE id='job3'")
    listing = client.get(BASE, params={"kind": "job", "project_id": project, "q": "job2"})
    assert listing.status_code == 200, listing.text
    assert listing.json()["total"] == 1
    assert client.get(BASE, params={"kind": "job"}).json()["total"] == 2
    assert client.get(BASE + "/jobs/job3").status_code == 404
    response = client.get(BASE + "/jobs/job2")
    assert response.status_code == 200, response.text
    evidence = response.json()
    assert evidence["kind"] == "job" and evidence["id"] == "job2"
    assert evidence["path"] == "/servers?server=1&job=job2"
    assert evidence["state"] == "running" and "运行中" in evidence["text"]
    assert "2026-02-03 12:34:56 UTC" in evidence["text"]
    assert evidence["updated_at"] == "2026-02-03T12:34:56.123456+00:00"
    assert "cafe123" in evidence["text"] and "a" * 64 in evidence["text"]
    for hidden in (
        "private-",
        "train.py",
        "not-shared",
        "argv",
        "test.invalid",
        "environment",
        "files",
    ):
        assert hidden not in listing.text + response.text
    key = create(
        client, "documents", kind="note", title="复核", body="任务 [1]", evidence=[evidence]
    )
    with database() as db:
        db.execute("UPDATE training_jobs SET state='failed' WHERE id='job2'")
    assert client.get(BASE + "/jobs/job2").json()["state"] == "failed"
    original = client.get(f"/api/documents/{key}/versions/1").json()
    assert original["document"]["evidence"] == [evidence]
