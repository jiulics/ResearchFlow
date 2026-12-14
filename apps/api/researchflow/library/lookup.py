"""Explicit metadata lookups. The input is an identifier, never a user-provided host."""

from urllib.parse import quote
from xml.etree import ElementTree

import httpx
from fastapi import HTTPException

from .crossref_text import readable_text
from .formats import year
from .identifiers import doi_key, for_lookup, same_preprint


def _doi(identifier: str) -> dict:
    response = httpx.get("https://api.crossref.org/works/" + quote(identifier, safe=""), timeout=10)
    response.raise_for_status()
    item = response.json()["message"]
    if not isinstance(item["DOI"], str) or doi_key(item["DOI"]) != identifier:
        raise HTTPException(502, "返回的 DOI 与查询编号不符，请重试")
    authors = [
        a.get("name") or ", ".join(a[k] for k in ("family", "given") if a.get(k))
        for a in item.get("author", [])
    ]
    return {
        "title": readable_text(item["title"][0]),
        "authors": authors,
        "doi": identifier,
        "arxiv_id": "",
        "url": item.get("URL", ""),
        "year": year(item.get("issued")),
        "abstract": readable_text(item.get("abstract")),
        "journal": readable_text((item.get("container-title") or [""])[0]),
    }


def _arxiv(identifier: str) -> dict:
    response = httpx.get(
        "https://export.arxiv.org/api/query", params={"id_list": identifier}, timeout=10
    )
    response.raise_for_status()
    entry = ElementTree.fromstring(response.content).find("{*}entry")
    if entry is None or entry.findtext("{*}title") == "Error":
        raise HTTPException(404, "未找到文献")
    returned = entry.findtext("{*}id")
    if returned and not same_preprint(identifier, returned):
        raise HTTPException(502, "返回的 arXiv 编号或版本与查询不符，请重试")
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
    doi, preprint = for_lookup(identifier)
    try:
        if doi:
            return _doi(doi)
        if preprint:
            return _arxiv(preprint)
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
