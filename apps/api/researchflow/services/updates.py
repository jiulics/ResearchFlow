"""Manual Windows release discovery. Only metadata is requested from GitHub."""

import re
from collections.abc import Iterator
from itertools import count

import httpx
from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict

router = APIRouter(prefix="/api/updates")
REPO = "jiulics/ResearchFlow"
RELEASES = f"https://github.com/{REPO}/releases"
API = f"https://api.github.com/repos/{REPO}/releases"
VERSION = re.compile(r"v?((?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2})")
DIGEST = re.compile(r"sha256:([0-9a-f]{64})", re.IGNORECASE)


class CheckOptions(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    include_prereleases: bool = False


def numeric(version: str) -> tuple[int, ...]:
    return tuple(map(int, version.split(".")))


def installer_for(release: dict, name: str) -> dict | None:
    assets = release.get("assets")
    if not isinstance(assets, list):
        return None
    for asset in assets:
        if not isinstance(asset, dict) or asset.get("name") != name:
            continue
        size = asset.get("size", 1)
        if asset.get("state", "uploaded") == "uploaded" and type(size) is int and size > 0:
            return asset
    return None


def release_details(current: str, release: dict, *, include_prereleases: bool = False) -> dict:
    tag = release.get("tag_name")
    match = VERSION.fullmatch(str(tag))
    preview = release.get("prerelease", False)
    if not match or release.get("draft") or not isinstance(preview, bool):
        raise ValueError("Invalid public release")
    if preview and not include_prereleases:
        raise ValueError("Expected a stable release")
    latest = match[1]
    asset_name = f"ResearchFlow_{latest}_x64-setup.exe"
    installer = installer_for(release, asset_name)
    digest = DIGEST.fullmatch(str(installer.get("digest"))) if installer else None
    return {
        "current": current,
        "latest": latest,
        "prerelease": preview,
        "available": bool(installer) and numeric(latest) > numeric(current),
        "release_url": f"{RELEASES}/tag/{tag}",
        "installer": asset_name if installer else None,
        "sha256": digest[1].lower() if digest else None,
    }


def fetch(page: int | None = None) -> httpx.Response:
    return httpx.get(
        f"{API}?per_page=100&page={page}" if page else f"{API}/latest",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "ResearchFlow"},
        trust_env=False,
        follow_redirects=False,
        timeout=10,
    )


def public_releases(current: str) -> Iterator[dict]:
    seen = set()
    for page in count(1):
        response = fetch(page)
        response.raise_for_status()
        rows = response.json()
        if not isinstance(rows, list):
            raise ValueError("Expected a release list")
        previous = len(seen)
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("tag_name"), str):
                continue
            seen.add(row["tag_name"])
            try:
                yield release_details(current, row, include_prereleases=True)
            except ValueError:
                continue
        # Only use the presence of another page. Never follow a remote URL.
        if "next" not in response.links:
            return
        if len(seen) == previous:
            raise ValueError("Repeated release page")


def latest_windows(current: str) -> dict | None:
    def order(item: dict):
        return numeric(item["latest"]), not item["prerelease"]

    versions = list(public_releases(current))
    if not versions:
        return None
    latest = max(versions, key=order)
    windows = max((v for v in versions if v["installer"]), key=order, default=None)
    if windows and numeric(windows["latest"]) < numeric(latest["latest"]):
        windows["missing_installer"] = latest["latest"]
    return windows or latest


@router.get("")
def version(request: Request):
    return {"current": request.app.version, "release_url": RELEASES}


@router.post("/check")
def check(request: Request, options: CheckOptions | None = None):
    current = request.app.version
    empty = {**version(request), "latest": None, "available": False}
    try:
        if options and options.include_prereleases:
            return latest_windows(current) or empty
        response = fetch()
        if response.status_code == 404:
            return empty
        response.raise_for_status()
        return release_details(current, response.json())
    except (httpx.HTTPError, ValueError, AttributeError, TypeError) as error:
        raise HTTPException(502, "无法获取 GitHub 发布信息，请稍后重试。") from error
