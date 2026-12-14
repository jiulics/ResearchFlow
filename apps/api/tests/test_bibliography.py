"""Metadata exchange and mocked lookups require no network, account or personal library."""

import httpx
import pytest

from researchflow.library import lookup
from researchflow.library.formats import decode


@pytest.mark.parametrize("kind,suffix", [("ris", "ris"), ("bibtex", "bib"), ("csl-json", "json")])
def test_roundtrip_metadata(client, kind, suffix):
    client.post("/api/tags", json={"name": "dataset"})
    body = {
        "title": "New method",
        "authors": ["Wang, Tao", "Zhou, Li"],
        "year": 2020,
        "doi": "10.1234/AB",
        "journal": "Test",
        "notes": "example",
        "tag_ids": [1],
        "arxiv_id": "2401.00001v1",
    }
    assert client.post("/api/papers", json=body).status_code == 201
    result = client.get("/api/bibliography/export", params={"format": kind})
    assert result.status_code == 200, result.text
    filename = "export." + suffix
    [(entry, tags)] = decode(filename, result.content)
    assert entry.doi == "10.1234/ab" and entry.authors == body["authors"]
    assert entry.year == 2020 and entry.arxiv_id == body["arxiv_id"] and entry.notes == "example"
    assert tags == ["dataset"]
    r = client.post("/api/bibliography/import", files={"file": (filename, result.content)})
    assert r.status_code == 201 and r.json()["duplicates"] == 1
    assert len(client.get("/api/papers").json()) == 1


def test_batch_version_and_metadata_identity(client):
    bib = b"""@article{first,title={Title},author={One and Two},eprint={2401.12345v1}}
    @article{second,title={Title},author={One and Two},eprint={2401.12345v2}}"""
    response = client.post("/api/bibliography/import", files={"file": ("two.bib", bib)})
    assert response.json()["imported"] == 2
    assert (
        client.post("/api/bibliography/import", files={"file": ("bad.ris", b"bad")}).status_code
        == 422
    )
    assert (
        client.post(
            "/api/papers", json={"title": "A", "doi": "https://doi.org/10.1234/ABC"}
        ).status_code
        == 201
    )
    assert client.post("/api/papers", json={"title": "B", "doi": "10.1234/abc"}).json()["duplicate"]
    assert len(client.get("/api/papers").json()) == 3


def test_lookup_only_accepts_identifiers(client, monkeypatch):
    def mock(url, **kwargs):
        r = httpx.Request("GET", url)
        if url.startswith("https://api.crossref.org/works/"):
            return httpx.Response(
                200,
                request=r,
                json={
                    "message": {
                        "title": ["Synthetic"],
                        "author": [{"given": "A", "family": "X"}],
                        "DOI": "10.1234/abc",
                        "issued": {"date-parts": [[2021]]},
                    }
                },
            )
        assert url == "https://export.arxiv.org/api/query"
        return httpx.Response(
            200,
            request=r,
            text="""<feed><entry><title>Test</title>
        <author><name>Alice</name></author><published>2022-01-01</published></entry></feed>""",
        )

    monkeypatch.setattr(lookup.httpx, "get", mock)
    path = "/api/bibliography/lookup?identifier="
    assert client.get(path + "https://example.org").status_code == 422
    doi = client.get(path + "10.1234/abc").json()
    assert doi["authors"] == ["X, A"] and doi["year"] == 2021
    arxiv = client.get(path + "2401.12345v2").json()
    assert arxiv["authors"] == ["Alice"] and arxiv["arxiv_id"] == "2401.12345v2"
    assert client.get("/api/papers").json() == []
