"""Recognize identifier links locally while keeping explicit arXiv versions distinct."""

import re
from urllib.parse import unquote

DOI = re.compile(r"10\.\d{4,9}/\S+", re.I)
ARXIV = re.compile(r"(?:\d{4}\.\d{4,5}|[a-z.-]+/\d{7})(?:v[1-9]\d*)?", re.I)
DOI_URL = re.compile(r"^https?://(?:dx\.)?doi\.org/", re.I)
ARXIV_URL = re.compile(r"^https?://(?:www\.)?arxiv\.org/(?:abs|pdf)/", re.I)


def doi_key(value: str) -> str:
    value = re.sub(r"^doi:\s*", "", value.strip(), flags=re.I)
    if DOI_URL.match(value):
        value = unquote(DOI_URL.sub("", value).split("?", 1)[0].split("#", 1)[0])
    return value.strip().lower()


def arxiv_key(value: str) -> str:
    value = re.sub(r"^arxiv:\s*", "", value.strip(), flags=re.I)
    if ARXIV_URL.match(value):
        value = unquote(ARXIV_URL.sub("", value).split("?", 1)[0].split("#", 1)[0]).rstrip("/")
        value = re.sub(r"\.pdf$", "", value, flags=re.I)
    return value.strip()


def identifier(value: str) -> str:
    text = value.strip()
    if DOI_URL.match(text) or text.casefold().startswith("doi:"):
        return doi_key(text)
    return arxiv_key(text)


def from_source_link(url: str) -> tuple[str, str]:
    """Infer a missing identifier only from a recognized, complete resolver URL."""
    text = url.strip()
    if DOI_URL.match(text):
        doi = doi_key(text)
        if DOI.fullmatch(doi):
            return doi, ""
    if ARXIV_URL.match(text):
        preprint = arxiv_key(text)
        if ARXIV.fullmatch(preprint):
            return "", preprint
    return "", ""
