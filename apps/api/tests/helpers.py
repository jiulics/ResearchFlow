"""Build multipart requests with the same field names as the local UI."""

from pathlib import Path

from fastapi.testclient import TestClient
from httpx2 import Response

EXAMPLES = Path(__file__).resolve().parents[3] / "examples"
METRIC = "metrics/mAP50-95(B)"


def upload(
    client: TestClient,
    data: bytes,
    filename: str = "results.csv",
    name: str = "实验 A",
    **fields: str,
) -> Response:
    return client.post(
        "/api/runs",
        files={"file": (filename, data, "text/csv")},
        data={"name": name, **fields},
    )
