"""Synthetic metadata replies exercise the single-record API used by the batch dialog."""

import httpx
import pytest

from researchflow.library import lookup

ENDPOINT = "/api/bibliography/lookup"


@pytest.mark.parametrize(
    "text",
    [
        "https://other.invalid/abs/2501.00123",
        "https://doi.org/2501.00123",
        "https://arxiv.org/html/10.5555/not-a-preprint",
        "arXiv:2501.00123v0",
        "2513.00001",
        "hep-th/9900123",
        "10.5555/abc?ref=ignored",
        "https://arxiv.org.invalid/pdf/2501.00123.pdf",
    ],
)
def test_invalid_links_do_not_access_the_network(client, monkeypatch, text):
    def fail(*args, **kwargs):
        pytest.fail("unexpected metadata request")

    monkeypatch.setattr(lookup.httpx, "get", fail)
    result = client.get(ENDPOINT, params={"identifier": text})
    assert result.status_code == 422


@pytest.mark.parametrize("doi,status", [("10.5555/AbC", 200), ("10.5555/other", 502)])
def test_crossref_identity_and_clean_url(client, monkeypatch, doi, status):
    def respond(url, **kwargs):
        assert url == "https://api.crossref.org/works/10.5555%2Fabc"
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            json={"message": {"title": ["Synthetic work"], "DOI": doi}},
        )

    monkeypatch.setattr(lookup.httpx, "get", respond)
    result = client.get(ENDPOINT, params={"identifier": "dx.doi.org/10.5555%2FABC?ref=x#p1"})
    assert result.status_code == status
    if status == 200:
        assert result.json()["doi"] == "10.5555/abc"
    assert client.get("/api/papers").json() == []


@pytest.mark.parametrize(
    "text,expected,returned,status",
    [
        ("https://arxiv.org/html/2501.00123v2#fig1", "2501.00123v2", "2501.00123v2", 200),
        ("arxiv.org/abs/2501.00123", "2501.00123", "2501.00123v5", 200),
        (
            "export.arxiv.org/pdf/hep-th/9901001V3.pdf?p=2",
            "hep-th/9901001v3",
            "hep-th/9901001v3",
            200,
        ),
        ("2501.00123v2", "2501.00123v2", "2501.00123v3", 502),
        ("2501.00123v2", "2501.00123v2", "2501.00123", 502),
        ("2501.00123", "2501.00123", "2501.00124v2", 502),
    ],
)
def test_arxiv_checks_returned_revision(client, monkeypatch, text, expected, returned, status):
    def respond(url, **kwargs):
        assert url == "https://export.arxiv.org/api/query"
        assert kwargs["params"] == {"id_list": expected}
        return httpx.Response(
            200,
            request=httpx.Request("GET", url),
            text=f"""<feed xmlns="http://www.w3.org/2005/Atom"><entry>
                <id>http://arxiv.org/abs/{returned}</id><title>Test</title>
            </entry></feed>""",
        )

    monkeypatch.setattr(lookup.httpx, "get", respond)
    result = client.get(ENDPOINT, params={"identifier": text})
    assert result.status_code == status, result.text
    if status == 200:
        assert result.json()["arxiv_id"] == expected
    else:
        assert "版本" in result.json()["detail"]
    assert client.get("/api/papers").json() == []
