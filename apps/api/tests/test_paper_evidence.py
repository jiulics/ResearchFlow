"""Search a bilingual passage, then recover the exact version and original paragraph."""

import hashlib
from urllib.parse import parse_qs, urlsplit

from researchflow.services import model
from researchflow.services.database import workspace

from .test_parallel_reading import upload
from .test_translation import wait


def ask(client, question: str, **overrides):
    data = {"papers": [1], "question": question} | overrides
    reply = client.post("/api/assistant", json=data)
    assert reply.is_success, reply.text
    return reply.json()["evidence"]


def test_jump_to_paragraph_and_use_a_revision_only_as_a_search_hint(client, monkeypatch):
    base = upload(client)
    received = []

    def model_reply(system, prompt, cfg):
        if "翻译" in system:
            return "校订前 " + prompt
        received.append(prompt)
        return "结果见 [1]"

    monkeypatch.setattr(model, "complete", model_reply)
    job = client.post(base + "/translate", json={"page": 1, "paragraphs": True}).json()
    wait(client, job["id"])
    row = client.get(base + "/translations").json()[0]
    parts = row["translated"].split("\n\n")
    index = next(i for i, text in enumerate(parts) if "Accuracy" in text)
    parts[index] = "桃树果实识别准确率为 93.5% [12]。"
    edit = row | {"translated": "\n\n".join(parts)}
    assert client.put(base + "/translations/1", json=edit).is_success
    item = ask(client, "桃树果实", generate=True)[0]
    source = "Accuracy was 93.5% [12]."
    assert item["text"] == source
    assert "[12]" not in received[0] and "原文编号 12" in received[0]
    assert "桃树果实识别准确率" not in received[0]
    assert all(not key.startswith("_") for key in item)
    location = urlsplit(item["path"])
    assert location.path == "/reader/1"
    assert parse_qs(location.query) == {
        "page": ["1"],
        "version": ["1"],
        "language": ["中文"],
        "paragraph": [str(index + 1)],
        "digest": [hashlib.sha256(source.encode()).hexdigest()],
    }
    assert client.get("/api/assistant").json()[0]["evidence"][0] == item


def test_ocr_revision_invalidates_old_translation_and_resolves_the_new_text(client):
    base = upload(client)
    new = "First block\n\nReconstructed plant counts"
    client.put(base + "/pages/2", json={"body": new})
    with workspace() as db:
        sha = db.execute("SELECT sha256 FROM paper_versions").fetchone()[0]
        db.execute(
            "INSERT INTO translations VALUES(?,2,'old','中文','Previous page','过时内容',CURRENT_TIMESTAMP)",
            (sha,),
        )
    item = ask(client, "Reconstructed")[0]
    assert item["text"] == "Reconstructed plant counts"
    assert "paragraph=2" in item["path"] and "page=2" in item["path"]
    old = ask(client, "过时内容")
    assert "过时内容" not in str(old)
    assert "译文" not in str(old)


def test_unselected_or_deleted_papers_are_not_reintroduced(client):
    upload(client)
    client.post("/api/papers", json={"title": "Indigo study"})
    only_second = ask(client, "Accuracy", papers=[2])
    assert {entry["id"] for entry in only_second} == {2}
    assert client.delete("/api/papers/1").is_success
    results = ask(client, "Accuracy", papers=[])
    assert all(entry["id"] == 2 for entry in results)
