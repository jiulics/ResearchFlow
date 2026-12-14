"""Check the same two native readings across the assistant, citations and project history."""

import pytest

from researchflow.services import model

from .helpers import METRIC, upload

URL = "/api/assistant"
COMPARE = {"question": "最后一轮相差多少？", "runs": [1, 2]}


def ask(client, **fields):
    response = client.post(URL, json=COMPARE | fields)
    assert response.status_code == 200, response.text
    return response.json()


def test_difference_reads_exact_epoch_and_history(client, sample_runs):
    result = ask(client, metric=METRIC)
    (pair,) = result["details"]["comparisons"]
    assert pair == {"left": 1, "right": 2, "delta": "0.1166", "notes": []}
    assert "0.7264 − 0.6098 = 0.1166" in result["answer"]
    a, b = result["evidence"]
    assert a["reading"]["line"] == 101 and b["reading"]["column"] == 2
    assert a["path"].endswith("&epoch=100")
    first = client.get(URL).json()[0]
    assert first["details"] == result["details"]
    assert first["evidence"] == result["evidence"]
    reverse = ask(client, runs=[2, 1, 2], training_log="Epoch 100")
    assert reverse["details"]["comparisons"] == [
        {"left": 2, "right": 3, "delta": "-0.1166", "notes": []}
    ]


def add(client, other, dataset="Demo", seed="0", evaluation="val"):
    raw = b"epoch,ap,loss\n1,0.25,1\n" + other
    result = upload(client, raw, dataset=dataset, seed=seed, evaluation=evaluation)
    assert result.status_code == 201, result.text


@pytest.mark.parametrize(
    ("other", "options", "message"),
    [
        (b"2,,0.1", {}, "最终轮读数缺失"),
        (b"3,0.3,0.1", {}, "最终轮次不同"),
        (b"2,0.3,0.1", {"dataset": "Other"}, "数据集不同"),
        (b"2,0.3,0.1", {"evaluation": "test"}, "评估设置不同"),
    ],
)
def test_incompatible(client, other, options, message):
    add(client, b"2,0.4,0.5")
    add(client, other, **options)
    result = ask(client, metric="ap")
    assert message in result["answer"]
    assert result["details"]["comparisons"][0]["delta"] is None
    if b",," in other:
        assert result["evidence"][1]["reading"]["value"] is None
        assert result["evidence"][1]["path"].endswith("epoch=2")


def test_zero_and_absent_columns(client):
    add(client, b"2,0,0.5")
    add(client, b"2,0.1,0.1", seed="1")
    (pair,) = ask(client, metric="ap")["details"]["comparisons"]
    assert pair["delta"] == "-0.1" and pair["notes"] == ["训练种子不同"]
    missing = ask(client, metric="unavailable")
    assert "缺少共同指标" in missing["answer"]
    assert missing["details"]["comparisons"][0]["delta"] is None


def test_limit_project_and_recall_project_in_history(client, sample_runs):
    client.post("/api/projects", json={"name": "果园", "run_ids": [1]})
    outside = client.post(URL, json=COMPARE | {"project_id": 1})
    assert outside.status_code == 422
    response = client.post(URL, json={"project_id": 1, "question": "最终轮"}).json()
    assert [e["id"] for e in response["evidence"]] == [1]
    assert client.get(URL).json()[0]["project_id"] == 1


def test_verify_model_decimal_claims_against_cited_evidence(client, sample_runs, monkeypatch):
    answers = iter(["相差 0.1166 [1][2]", "相差 0.9964 [1]", "0.1166 [1]", "结果 [3]"])

    def provider(system, prompt, cfg):
        assert "0.7264 − 0.6098 = 0.1166" in prompt
        return next(answers)

    monkeypatch.setattr(model, "complete", provider)
    result = ask(client, generate=True)
    assert result["details"]["checks"] == {"references": [1, 2], "warnings": [], "figures": 1}
    for numeric in ("0.9964", "0.1166"):
        disagreement = ask(client, generate=True)
        assert numeric in disagreement["details"]["checks"]["warnings"][0]
    assert "引用编号缺失" in ask(client, generate=True)["answer"]


def test_remove_analysis_preserves_generated_report(client, sample_runs):
    item = ask(client)
    doc = client.post(
        "/api/documents",
        json={
            "kind": "report",
            "title": item["question"],
            "body": item["answer"],
            "evidence": item["evidence"],
            "runs": [1, 2],
        },
    )
    assert doc.status_code == 201
    path = f"{URL}/{item['id']}"
    assert client.delete(path).status_code == 204
    assert client.get(URL).json() == []
    assert client.delete(path).status_code == 404
    report = client.get(f"/api/documents/{doc.json()['id']}").json()
    assert report["evidence"] == item["evidence"]
    assert "0.1166" in report["body"]
