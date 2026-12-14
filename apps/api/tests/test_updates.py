"""Public release checks are explicit and never use a URL from remote metadata."""

import httpx
import pytest

from researchflow.services import updates

PATH = "/api/updates/check"
API = "https://api.github.com/repos/jiulics/ResearchFlow/releases"
PREVIEW = {"include_prereleases": True}


def release(number="0.10.0", preview=True, digest="sha256:" + "B" * 64):
    return {
        "tag_name": "v" + number,
        "draft": False,
        "prerelease": preview,
        "html_url": "https://example.invalid/untrusted",
        "assets": [
            {
                "name": f"ResearchFlow_{number}_x64-setup.exe",
                "state": "uploaded",
                "size": 1234,
                "digest": digest,
                "browser_download_url": "https://example.invalid/never-fetch",
            }
        ],
    }


def mock_github(monkeypatch, *replies):
    calls = []
    results = iter(replies)

    def fetch(url, **options):
        assert options["trust_env"] is False and options["follow_redirects"] is False
        assert set(options["headers"]) == {"Accept", "User-Agent"}
        assert set(options) == {"headers", "trust_env", "follow_redirects", "timeout"}
        calls.append(url)
        status, payload, *headers = next(results)
        return httpx.Response(
            status,
            json=payload,
            request=httpx.Request("GET", url),
            headers=headers[0] if headers else {},
        )

    monkeypatch.setattr(updates.httpx, "get", fetch)
    return calls


def test_check_is_manual_and_stable_by_default(client, monkeypatch):
    current = release("1.0.0", False)
    calls = mock_github(monkeypatch, (404, {}), (200, current))
    assert client.get("/api/updates").json()["release_url"] == updates.RELEASES
    assert calls == []
    empty = client.post(PATH).json()
    assert empty["latest"] is None and not empty["available"]
    data = client.post(PATH, json={}).json()
    assert data["release_url"] == updates.RELEASES + "/tag/v1.0.0"
    assert not data["prerelease"]
    assert calls == [API + "/latest"] * 2


def test_numeric_highest_eligible_release_across_pages(client, monkeypatch):
    client.app.version = "0.9.99"
    items = [
        release("0.9.10", False),
        release("9.0.0") | {"draft": True},
        release("0.10.0/redirect"),
        None,
        {"tag_name": ["v1.0.0"]},
        release("0.11.0") | {"assets": []},
        release("0.12.0") | {"assets": [{"name": "Other_0.12.0_x64-setup.exe"}]},
    ]
    link = {"Link": '<https://example.invalid/forged>; rel="next"'}
    calls = mock_github(monkeypatch, (200, items, link), (200, [release(), release("0.2.0")]))
    data = client.post(PATH, json=PREVIEW).json()
    assert data["latest"] == "0.10.0" and data["available"] and data["prerelease"]
    assert data["release_url"] == updates.RELEASES + "/tag/v0.10.0"
    assert data["installer"] == "ResearchFlow_0.10.0_x64-setup.exe"
    assert data["sha256"] == "b" * 64
    assert data["missing_installer"] == "0.12.0"
    assert calls == [API + "?per_page=100&page=1", API + "?per_page=100&page=2"]


def test_preview_also_includes_stable_and_never_recommends_downgrades(client, monkeypatch):
    client.app.version = "1.10.1"
    latest = release("1.10.0", False, digest="sha256:abc")
    mock_github(monkeypatch, (200, [latest, release("1.9.9")]))
    data = client.post(PATH, json=PREVIEW).json()
    assert not data["prerelease"] and not data["available"]
    assert data["latest"] == "1.10.0" and data["sha256"] is None


@pytest.mark.parametrize("update", [{"state": "starter"}, {"size": 0}, {"size": None}])
def test_unfinished_installers_cannot_be_presented_for_verification(client, monkeypatch, update):
    item = release("9.12.0")
    item["assets"][0].update(update)
    mock_github(monkeypatch, (200, [item]))
    result = client.post(PATH, json=PREVIEW).json()
    assert result["installer"] is result["sha256"] is None
    assert result["latest"] == "9.12.0" and not result["available"]


def test_empty_public_releases_and_invalid_options(client, monkeypatch):
    calls = mock_github(monkeypatch, (200, [release() | {"draft": True}, release("12.03.0")]))
    for body in [{"include_prereleases": "false"}, {"url": "https://example.invalid"}]:
        assert client.post(PATH, json=body).status_code == 422
    assert calls == []
    data = client.post(PATH, json=PREVIEW).json()
    assert data["latest"] is None and not data["available"]


@pytest.mark.parametrize(
    "status,payload,options",
    [
        (200, {}, PREVIEW),
        (302, {}, PREVIEW),
        (403, {}, PREVIEW),
        (404, {}, PREVIEW),
        (200, release(), {}),
        (200, release("2.0.0?bad", False), {}),
    ],
)
def test_failure_does_not_expose_remote_messages(client, monkeypatch, status, payload, options):
    calls = mock_github(monkeypatch, (status, payload, {"Location": "https://example.invalid/"}))
    result = client.post(PATH, json=options)
    assert result.status_code == 502 and "example.invalid" not in result.text
    assert len(calls) == 1


def test_repeated_page_fails_instead_of_looping_or_claiming_latest(client, monkeypatch):
    page = (200, [release()], {"Link": '<https://example.invalid/unused>; rel="next"'})
    calls = mock_github(monkeypatch, page, page)
    assert client.post(PATH, json=PREVIEW).status_code == 502
    assert len(calls) == 2


def test_network_timeouts_can_be_retried_without_a_partial_result(client, monkeypatch):
    def timeout(*args, **kwargs):
        raise httpx.ReadTimeout("Temporary error at example.invalid")

    monkeypatch.setattr(updates.httpx, "get", timeout)
    result = client.post(PATH, json=PREVIEW)
    assert result.status_code == 502 and "example.invalid" not in result.text
    mock_github(monkeypatch, (200, [release()]))
    assert client.post(PATH, json=PREVIEW).json()["latest"] == "0.10.0"
