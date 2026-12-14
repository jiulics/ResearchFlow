"""Compact global lookup, including body matches and mixed-language metadata."""

from .test_project_home import create, seed_jobs_and_plots

PATH = "/api/projects/search"


def search(client, query):
    response = client.post(PATH, json={"q": query})
    assert response.status_code == 200, response.text
    items = response.json()["items"]
    for item in items:
        assert set(item) <= {"kind", "name", "id", "version_id", "version", "server_id"}
    return items


def test_search_across_workspaces_keeps_matched_content_local(client, sample_runs):
    project = create(client, "projects", name="试验摘要", description="Synthetic 数据集私有描述")
    paper = create(
        client,
        "papers",
        title="量化分析",
        authors=["Éric Tan"],
        doi="10.1234/mock",
        abstract="Private Searchable Abstract",
    )
    for kind in ["note", "report"]:
        create(client, "documents", kind=kind, title="周记", body="private marker " * 200)
    seed_jobs_and_plots()
    assert search(client, "ｓｙｎ 数据集") == [
        {"id": project, "kind": "projects", "name": "试验摘要"}
    ]
    assert search(client, "ÉRIC abstract")[0]["id"] == paper
    assert search(client, "https://doi.org/10.1234/MOCK")[0]["kind"] == "papers"
    assert {row["kind"] for row in search(client, "private")} == {"notes", "papers", "reports"}
    assert {row["kind"] for row in search(client, "results.csv")} == {"runs"}
    assert search(client, "SCorE")[0] == {"kind": "plots", "id": 1, "name": "Chart", "version": 2}
    assert search(client, "Lab job1") == [
        {"id": "job1", "name": "Same title", "kind": "jobs", "server_id": 1}
    ]
    assert not search(client, "train.py")
    assert not search(client, "test.invalid")
    assert len(search(client, "")) <= 14
    client.delete("/api/projects/1")
    client.delete("/api/papers/1")
    assert not search(client, "试验摘要")
    assert not search(client, "量化分析")


def test_full_title_wins_and_large_groups_do_not_hide_matching_notes(client):
    create(client, "papers", title="Synthetic")
    for i in range(38):
        create(client, "papers", title=f"Result {i}", abstract="Synthetic researcher")
    create(client, "documents", kind="note", title="Summary", body="synthetic researcher")
    items = search(client, "synthetic")
    assert len(items) == 32 and items[0]["name"] == "Synthetic"
    assert items[1]["kind"] == "notes"
    assert len(search(client, "文献")) == 32
    assert search(client, "%%' OR 1=1") == []
    assert client.post(PATH, json={"q": "A" * 501}).status_code == 422
