"""Application assembly and browser request boundaries."""

from fastapi.testclient import TestClient

from researchflow.main import create_app


def test_origin_and_host_guards(client):
    assert client.get("/api/health").json() == {"status": "ok"}
    assert client.get("/api/runs", headers={"Host": "example.org"}).status_code == 400
    for headers in [
        {"Origin": "https://example.org"},
        {"Origin": "null"},
        {"Sec-Fetch-Site": "cross-site"},
        {"Origin": "http://127.0.0.1:9000", "Host": "127.0.0.1:8000"},
    ]:
        assert client.post("/api/runs", headers=headers).status_code == 403
        assert client.delete("/api/runs/1", headers=headers).status_code == 403
    for host in ("localhost:5173", "127.0.0.1:5173", "127.0.0.1:8000"):
        assert (
            client.delete(
                "/api/runs/1", headers={"Host": host, "Origin": "http://" + host}
            ).status_code
            == 404
        )


def test_static_mount_is_optional_and_api_takes_priority(database, monkeypatch, tmp_path):
    web = tmp_path / "dist"
    web.mkdir()
    (web / "index.html").write_text("hello")
    monkeypatch.setenv("RESEARCHFLOW_WEB_DIR", str(web))
    app = create_app()
    assert not database.exists()
    with TestClient(app) as client:
        assert client.get("/").text == "hello"
        assert client.get("/api/health").json()["status"] == "ok"


def test_documented_response_types(client):
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    for path, model in [
        ("/api/runs/{run_id}", "Detail"),
        ("/api/runs/{run_id}/source", "Source"),
    ]:
        content = paths[path]["get"]["responses"]["200"]["content"]
        assert content["application/json"]["schema"]["$ref"] == f"#/components/schemas/{model}"
    assert "text/csv" in paths["/api/export.csv"]["get"]["responses"]["200"]["content"]
