"""Each test gets a separate temporary database and no public web directory."""

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from researchflow.main import create_app
from researchflow.schemas import Run

from .helpers import EXAMPLES, upload


# A service test may open SQLite without requesting a TestClient.
@pytest.fixture(autouse=True)
def database(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    db = tmp_path / "private" / "runs.sqlite3"
    monkeypatch.setenv("RESEARCHFLOW_DB", str(db))
    monkeypatch.delenv("RESEARCHFLOW_WEB_DIR", raising=False)
    return db


@pytest.fixture
def client(database: Path) -> Iterator[TestClient]:
    with TestClient(create_app()) as session:
        yield session


@pytest.fixture
def sample_runs(database: Path) -> list[Run]:

    runs: list[Run] = []
    with TestClient(create_app()) as session:
        for name in ["augment", "baseline"]:
            data = (EXAMPLES / name / "results.csv").read_bytes()
            response = upload(
                session, data, name=name, dataset="Orchard-demo", seed="42", evaluation="验证集"
            )
            assert response.status_code == 201, response.text
            runs.append(response.json())
    return runs
