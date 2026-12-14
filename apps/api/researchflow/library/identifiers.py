"""Recognize identifier links locally while keeping explicit arXiv versions distinct."""

import re
from urllib.parse import unquote

DOI = re.compile(r"10\.\d{4,9}/\S+", re.I)
MONTH = r"\d{2}(?:0[1-9]|1[0-2])"
ARXIV = re.compile(rf"(?:{MONTH}\.\d{{4,5}}|[a-z][a-z.-]*/{MONTH}\d{{3}})(?:v[1-9]\d*)?", re.I)
DOI_URL = re.compile(r"^(?:https?://)?(?:dx\.)?doi\.org/", re.I)
ARXIV_URL = re.compile(r"^(?:https?://)?(?:(?:www|export)\.)?arxiv\.org/(?:abs|pdf|html)/", re.I)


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
    return re.sub(r"V([1-9]\d*)$", r"v\1", value.strip())


def identifier(value: str) -> str:
    text = value.strip()
    if DOI_URL.match(text) or text.casefold().startswith("doi:"):
        return doi_key(text)
    return arxiv_key(text)


def for_lookup(value: str) -> tuple[str, str]:
    """A typed resolver must contain an identifier of that same type."""
    text = value.strip()
    doi = doi_key(text)
    preprint = arxiv_key(text)
    if DOI.fullmatch(doi) and not any(part in doi for part in ("?", "#", "://")):
        return doi, ""
    if ARXIV.fullmatch(preprint):
        return "", preprint
    return "", ""


def same_preprint(requested: str, returned: str) -> bool:
    """A versionless lookup may resolve to any revision of that same work."""
    actual = arxiv_key(returned).lower()
    return bool(ARXIV.fullmatch(actual)) and requested.lower() in (
        actual,
        re.sub(r"v[1-9]\d*$", "", actual),
    )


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
