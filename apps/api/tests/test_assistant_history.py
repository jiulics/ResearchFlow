"""Indexed list responses must not return every full answer and source on page load."""

import json

from researchflow.services.database import workspace


def seed(count, project=None):
    with workspace() as db:
        for i in range(1, count + 1):
            answer = "　Ｆｉｇｕｒｅ_１００％　" if i == 2 else "研究记录 " + str(i)
            key = db.execute(
                "INSERT INTO analyses(question,answer,model,evidence) VALUES(?,?,?,?)",
                (f"问{1000 + i}", answer, "offline", json.dumps([{"text": "x" * 9000}])),
            ).lastrowid
            if i == 2 and project:
                db.execute("INSERT INTO analysis_details VALUES(?,?,?)", (key, project, "{}"))


def test_older_pages_do_not_need_to_load_large_citation_snapshots(client):
    seed(105)
    first = client.get("/api/assistant/catalog")
    assert first.is_success
    listings = first.json()
    assert listings["total"] == 105
    assert len(listings["items"]) == listings["page_size"] == 20
    assert listings["items"][0]["id"] == 105
    assert len(first.content) < 7000
    last = client.get("/api/assistant/catalog?page=27").json()
    assert last["page"] == 6 and last["items"][-1]["id"] == 1
    assert len(client.get("/api/assistant").json()) == 100
    detail = client.get("/api/assistant/1").json()
    assert detail["answer"] == "研究记录 1" and len(detail["evidence"][0]["text"]) == 9000
    assert client.delete("/api/assistant/1").status_code == 204
    assert client.get("/api/assistant/1").status_code == 404
    assert client.get("/api/assistant/catalog?page=6").json()["total"] == 104


def test_projects_and_unicode_literal_search_include_old_answers(client):
    project = client.post("/api/projects", json={"name": "果园"}).json()["id"]
    seed(3, project)

    def catalog(**params):
        return client.get("/api/assistant/catalog", params=params).json()

    assert catalog(project_id=project)["total"] == 1
    assert catalog(q="figure_100%")["items"][0]["id"] == 2
    assert catalog(q="_")["total"] == 1
    assert catalog(project_id=project, q="问1003")["total"] == 0
    assert catalog(q="问１００１")["total"] == 1
    assert catalog(q="' OR '1'='1")["total"] == 0
    assert client.get("/api/assistant/catalog?page=0").status_code == 422
