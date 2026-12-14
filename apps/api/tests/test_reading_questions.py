"""Questions pinned to the exact paragraphs seen by the reader."""

from hashlib import sha256
from unicodedata import normalize
from urllib.parse import parse_qs, urlsplit

import pytest

from researchflow.services import model

from .parallel_pdf import paper
from .test_parallel_reading import upload


def selection(client, base, *terms, page=1):
    layout = client.get(f"{base}/paragraphs/{page}").json()
    paragraphs = []
    for term in terms:
        index, raw = next(
            (i, p["original"]) for i, p in enumerate(layout["items"], 1) if term in p["original"]
        )
        text = " ".join(normalize("NFC", raw).split())
        paragraphs.append({"index": index, "digest": sha256(text.encode()).hexdigest()})
    return {
        "paper_id": 1,
        "version_id": layout["version_id"],
        "page": page,
        "paragraphs": paragraphs,
    }


def ask(client, reading, **options):
    return client.post(
        "/api/assistant", json={"question": "检查所选结果。", "reading": reading, **options}
    )


def test_older_pdf_only_sends_the_two_requested_paragraphs_in_order(client, monkeypatch):
    scope = selection(client, upload(client), "E=mc", "Accuracy")
    res = client.post("/api/papers/1/versions", files={"file": ("v2.pdf", paper(revision="B"))})
    res.raise_for_status()
    prompts = []

    def reply(system, prompt, cfg):
        prompts.append(prompt)
        return "Accuracy was 93.5% [2]"

    monkeypatch.setattr(model, "complete", reply)
    result = ask(client, scope, generate=True)
    assert result.is_success, result.text
    record = result.json()
    assert record["details"]["reading"] == scope
    assert not record["details"]["checks"]["warnings"]
    assert len(prompts) == 1
    assert "Summary" not in prompts[0] and "opening" not in prompts[0]
    assert prompts[0].index("E=mc") < prompts[0].index("Accuracy")
    assert "原文编号 12" in prompts[0] and "[12]" not in prompts[0]
    assert len(record["evidence"]) == 2
    for item, chosen in zip(record["evidence"], scope["paragraphs"], strict=True):
        parsed = urlsplit(item["path"])
        query = parse_qs(parsed.query)
        assert parsed.path == "/reader/1"
        assert query["digest"] == [chosen["digest"]]
        assert query["paragraph"] == [str(chosen["index"])]
        assert query["page"] == ["1"] and query["version"] == ["1"]
    assert client.get("/api/assistant").json()[0]["evidence"] == record["evidence"]


def test_local_excerpt_has_no_model_call_and_stays_linked_after_ocr_correction(client, monkeypatch):
    monkeypatch.setattr(model, "complete", lambda *_: pytest.fail("unexpected model call"))
    base = upload(client)
    client.put(base + "/pages/2", json={"body": "First\n\nOCR text 9%"}).raise_for_status()
    scope = selection(client, base, "OCR", page=2)
    saved = ask(client, scope)
    assert saved.is_success, saved.text
    client.put(base + "/pages/2", json={"body": "First\n\nRevised 12%"}).raise_for_status()
    stale = ask(client, scope, generate=True)
    assert stale.status_code == 409
    history = client.get("/api/assistant").json()
    assert len(history) == 1 and history[0]["evidence"][0]["text"] == "OCR text 9%"


@pytest.mark.parametrize(
    "mix", [{"papers": [1]}, {"runs": [1]}, {"project_id": 1}, {"training_log": "other"}]
)
def test_cannot_mix_a_reading_request_with_other_sources(client, mix):
    scope = selection(client, upload(client), "Accuracy")
    assert ask(client, scope, **mix).status_code == 422
    assert client.get("/api/assistant").json() == []


def test_invalid_or_ambiguous_source_is_never_replaced_by_search(client):
    scope = selection(client, upload(client), "Accuracy")
    for refs in ([], scope["paragraphs"] * 2, [{"index": 1, "digest": "abc"}]):
        assert ask(client, {**scope, "paragraphs": refs}).status_code == 422
    for changed in ({"page": 2}, {"paragraphs": [{"index": 999, "digest": "f" * 64}]}):
        assert ask(client, scope | changed).status_code == 409
    assert ask(client, scope | {"version_id": 25}).status_code == 404
    assert client.get("/api/assistant").json() == []
