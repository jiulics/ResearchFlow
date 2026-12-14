"""Static assets must load even if another application registered a Windows file type."""

import mimetypes

from fastapi.testclient import TestClient

from researchflow.main import create_app


def test_script_and_worker_types_are_local_to_web_assets(tmp_path, monkeypatch):
    web = tmp_path / "dist"
    assets = web / "assets"
    assets.mkdir(parents=True)
    monkeypatch.setenv("RESEARCHFLOW_WEB_DIR", str(web))
    types = {
        ".js": "text/javascript",
        ".mjs": "text/javascript",
        ".css": "text/css",
        ".wasm": "application/wasm",
    }
    mimetypes.guess_type("first.js")
    for suffix in types:
        (assets / f"worker{suffix}").write_bytes(b"test")
        monkeypatch.setitem(mimetypes.types_map, suffix, "application/octet-stream")

    with TestClient(create_app()) as client:
        for suffix, expected in types.items():
            url = "/assets/worker" + suffix
            response = client.get(url + "?v=1")
            assert response.content == b"test"
            assert response.headers["content-type"].split(";")[0] == expected
            partial = client.get(url, headers={"Range": "bytes=0-1"})
            assert partial.status_code == 206 and partial.content == b"te"
            assert partial.headers["content-type"].split(";")[0] == expected
            assert mimetypes.guess_type("outside" + suffix)[0] == "application/octet-stream"

        assert client.get("/assets/missing.mjs").status_code == 404
