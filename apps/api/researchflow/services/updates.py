"""Manually check the public, stable Windows release without sending local research data."""

import re

import httpx
from fastapi import APIRouter, HTTPException, Request

router = APIRouter(prefix="/api/updates")
REPO = "jiulics/ResearchFlow"
RELEASES = f"https://github.com/{REPO}/releases"
STABLE = re.compile(r"v?((?:0|[1-9][0-9]{0,8})(?:\.(?:0|[1-9][0-9]{0,8})){2})")
DIGEST = re.compile(r"sha256:([0-9a-f]{64})", re.IGNORECASE)


def release_details(current: str, release: dict) -> dict:
    tag = release.get("tag_name")
    match = STABLE.fullmatch(str(tag))
    if not match or release.get("draft") or release.get("prerelease"):
        raise ValueError("Not a stable release")
    latest = match[1]
    asset_name = f"ResearchFlow_{latest}_x64-setup.exe"
    installer = next(
        (item for item in release["assets"] if item.get("name") == asset_name),
        None,
    )
    digest = DIGEST.fullmatch(str(installer.get("digest"))) if installer else None
    return {
        "current": current,
        "latest": latest,
        "available": tuple(map(int, latest.split("."))) > tuple(map(int, current.split("."))),
        "release_url": f"{RELEASES}/tag/{tag}",
        "installer": asset_name if installer else None,
        "sha256": digest[1].lower() if digest else None,
    }


@router.get("")
def version(request: Request):
    return {"current": request.app.version, "release_url": RELEASES}


@router.post("/check")
def check(request: Request):
    try:
        result = httpx.get(
            f"https://api.github.com/repos/{REPO}/releases/latest",
            headers={"Accept": "application/vnd.github+json", "User-Agent": "ResearchFlow"},
            trust_env=False,
            follow_redirects=False,
            timeout=10,
        )
        if result.status_code == 404:
            return {**version(request), "latest": None, "available": False}
        result.raise_for_status()
        return release_details(request.app.version, result.json())
    except (httpx.HTTPError, ValueError, KeyError, AttributeError, TypeError) as error:
        raise HTTPException(502, "无法获取 GitHub 正式版信息，请稍后重试。") from error
