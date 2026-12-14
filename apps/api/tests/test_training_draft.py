"""Drafts expose only the goal and template to a previously displayed provider."""

import json

import pytest

from researchflow.remote import training, transport
from researchflow.services import model

URL = "/api/servers/training-draft"
CONFIG = {"url": "http://127.0.0.1:11434/v1", "model": "synthetic", "glossary": "private"}
GOAL = {"template": "python", "goal": "比较两个学习率，固定种子为零"}


@pytest.fixture
def provider(client, monkeypatch):
    def unexpected(*args, **kwargs):
        pytest.fail("Training drafts must not submit a job or establish SSH")

    monkeypatch.setattr(transport, "session", unexpected)
    monkeypatch.setattr(training, "submit", unexpected)
    assert client.put("/api/model", json=CONFIG).is_success
    result = client.get(URL)
    assert result.json() == {"url": CONFIG["url"], "model": CONFIG["model"]}
    return {"If-Match": result.headers["etag"]}


def test_only_goal_and_template_reach_provider(client, provider, monkeypatch):
    calls = []

    def complete(system, prompt, cfg):
        calls.append((system, prompt, cfg["model"]))
        return '{"seed":0,"epochs":20,"batch_size":8,"weight_decay":0,"learning_rate":0.0003}'

    monkeypatch.setattr(model, "complete", complete)
    assert client.get(URL).is_success
    assert not calls
    response = client.post(URL, headers=provider, json=GOAL)
    assert response.is_success
    assert len(calls) == 1
    system, prompt, name = calls[0]
    assert name == CONFIG["model"] and json.loads(prompt) == GOAL
    assert CONFIG["glossary"] not in prompt + system and GOAL["goal"] not in system
    result = response.json()
    assert set(result) == {"template", "parameters"} and result["template"] == "python"
    values = {p["key"]: p for p in result["parameters"]}
    assert values["seed"]["value"] == values["weight_decay"]["value"] == 0
    assert values["epochs"]["value"] == 20 and values["epochs"]["step"] == 1
    assert values["learning_rate"]["value"] == 0.0003
    assert client.get("/api/servers").json() == []


def test_model_must_match_preview_and_goal_must_be_explicit(client, provider, monkeypatch):
    def block(*args):
        pytest.fail("Invalid request must not reach a model")

    monkeypatch.setattr(model, "complete", block)
    assert client.post(URL, json=GOAL).status_code == 422
    for patch in [
        {"entry": "training.py"},
        {"arguments": ["--epochs"]},
        {"server_id": 1},
        {"goal": "   "},
        {"goal": "a" * 1001},
        {"template": "unrecognized"},
    ]:
        assert client.post(URL, headers=provider, json=GOAL | patch).status_code == 422
    for change in [{"model": "changed"}, {"url": "https://changed.example.org/v1"}]:
        assert client.put("/api/model", json=CONFIG | change).is_success
        assert client.post(URL, headers=provider, json=GOAL).status_code == 412
    assert client.put("/api/model", json=CONFIG | {"model": ""}).is_success
    assert client.post(URL, headers=provider, json=GOAL).status_code == 409


@pytest.mark.parametrize(
    "reply",
    [
        '{"epochs":1,"command":"start"}',
        '{"entry":"script.py"}',
        '{"executable":"python3"}',
        '{"server_id":1}',
        '{"device":0}',
        '{"arguments":["--lr","0.1"]}',
        '{"template":"yolo"}',
        '{"goal":"changed"}',
        '{"epochs":10,"epochs":20}',
        '{"epochs":1.5}',
        '{"epochs":true}',
        '{"batch_size":1025}',
        '{"learning_rate":0}',
        '{"weight_decay":NaN}',
        '{"learning_rate":1e400}',
        '{"seed":"42"}',
        '{"seed":-1}',
        '{"seed":2147483648}',
        '{"image_size":640}',
        "null",
        "{}",
        "[]",
        "epochs=50",
    ],
)
def test_non_numeric_or_extra_model_output_is_rejected(client, provider, monkeypatch, reply):
    monkeypatch.setattr(model, "complete", lambda *args: reply)
    response = client.post(URL, headers=provider, json=GOAL)
    assert response.status_code == 502
    assert "parameters" not in response.json() and reply not in response.json()["detail"]


def test_yolo_image_size_requires_multiple_of_32(client, provider, monkeypatch):
    goal = GOAL | {"template": "yolo"}
    monkeypatch.setattr(model, "complete", lambda *args: '{"image_size":641}')
    assert client.post(URL, headers=provider, json=goal).status_code == 502
    monkeypatch.setattr(model, "complete", lambda *args: '{"image_size":640}')
    field = client.post(URL, headers=provider, json=goal).json()["parameters"][0]
    assert field["value"] == 640 and field["step"] == 32
