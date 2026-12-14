"""Explicit metadata lookups. The input is an identifier, never a user-provided host."""

import re
from urllib.parse import quote
from xml.etree import ElementTree

import httpx
from fastapi import HTTPException

from .formats import year

DOI = re.compile(r"10\.\d{4,9}/\S+", re.I)
ARXIV = re.compile(r"(?:\d{4}\.\d{4,5}|[a-z.-]+/\d{7})(?:v[1-9]\d*)?", re.I)


def _doi(identifier: str) -> dict:
    response = httpx.get("https://api.crossref.org/works/" + quote(identifier, safe=""), timeout=10)
    response.raise_for_status()
    item = response.json()["message"]
    authors = [
        a.get("name") or ", ".join(a[k] for k in ("family", "given") if a.get(k))
        for a in item.get("author", [])
    ]
    return {
        "title": item["title"][0],
        "authors": authors,
        "doi": item["DOI"],
        "arxiv_id": "",
        "url": item.get("URL", ""),
        "year": year(item.get("issued")),
        "abstract": item.get("abstract", ""),
        "journal": (item.get("container-title") or [""])[0],
    }


def _arxiv(identifier: str) -> dict:
    response = httpx.get(
        "https://export.arxiv.org/api/query", params={"id_list": identifier}, timeout=10
    )
    response.raise_for_status()
    entry = ElementTree.fromstring(response.content).find("{*}entry")
    if entry is None or entry.findtext("{*}title") == "Error":
        raise HTTPException(404, "未找到文献")
    return {
        "title": " ".join(entry.findtext("{*}title", "").split()),
        "authors": [node.text for node in entry.findall("{*}author/{*}name")],
        "year": year(entry.findtext("{*}published")),
        "abstract": entry.findtext("{*}summary", "").strip(),
        "doi": entry.findtext("{*}doi", ""),
        "journal": entry.findtext("{*}journal_ref", ""),
        "arxiv_id": identifier,
        "url": "https://arxiv.org/abs/" + identifier,
    }


def lookup(identifier: str) -> dict:
    identifier = re.sub(
        r"^(?:doi:|arxiv:|https?://(?:(?:dx\.)?doi.org/|arxiv.org/abs/))",
        "",
        identifier.strip(),
        flags=re.I,
    ).strip()
    try:
        if DOI.fullmatch(identifier):
            return _doi(identifier)
        if ARXIV.fullmatch(identifier):
            return _arxiv(identifier)
        raise HTTPException(422, "请输入 DOI 或 arXiv 编号")
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 404:
            raise HTTPException(404, "未找到文献") from exc
        raise HTTPException(502, "书目服务暂时不可用") from exc
    except (
        httpx.HTTPError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        ElementTree.ParseError,
    ) as exc:
        raise HTTPException(502, "未能从书目服务获取有效记录，请稍后重试") from exc
