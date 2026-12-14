"""Public, reviewable PDF links. Looking up metadata never fetches an external resource."""

import json
import re
from sqlite3 import Connection
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

PUBLIC_NAME = re.compile(r"(?:[a-z0-9-]+\.)+[a-z][a-z0-9-]+\Z")
PARAMETERS = {
    "id",
    "article",
    "articleid",
    "article_id",
    "arnumber",
    "paperid",
    "paper_id",
    "doi",
    "arxiv_id",
    "pii",
    "pmcid",
    "pmid",
    "pid",
    "record",
    "recordid",
    "documentid",
    "sequence",
    "version",
    "volume",
    "issue",
    "format",
    "type",
    "download",
    "pdf",
}
VALUE = re.compile(r"[A-Za-z0-9._:()/+-]{1,240}\Z")


def public_pdf_url(value) -> str:
    if not isinstance(value, str) or "\\" in value or re.search(r"\s", value):
        return ""
    try:
        url = urlsplit(value)
        host = (url.hostname or "").rstrip(".")
        if url.scheme not in ("https", "http") or url.port not in (None, 80, 443):
            return ""
        if url.username is not None or not PUBLIC_NAME.fullmatch(host):
            return ""
        if host.endswith((".localhost", ".local", ".internal", ".lan", ".home.arpa")):
            return ""
        kept = []
        for key, item in parse_qsl(url.query, keep_blank_values=True):
            name = key.casefold()
            if name.startswith("utm_") or name in {"fbclid", "gclid"}:
                continue
            if name not in PARAMETERS or not VALUE.fullmatch(item) or "//" in item:
                return ""
            kept.append((key, item))
        if not url.path.strip("/") and not kept:
            return ""
        return urlunsplit((url.scheme, url.netloc.lower(), url.path, urlencode(kept), ""))
    except ValueError:
        return ""


def attach_pdf_links(db: Connection, papers: list[dict]) -> list[dict]:
    """Use current and merged source IDs without changing link ownership on merge or undo."""
    owners = {p["id"] for p in papers} | {p["merged_from"] for p in papers if p["merged_from"]}
    links = {key: set() for key in owners}
    rows = db.execute(
        "SELECT paper_id,url FROM paper_pdf_links WHERE paper_id IN (SELECT value FROM json_each(?))",
        (json.dumps(list(owners)),),
    )
    for key, value in rows:
        if url := public_pdf_url(value):
            links[key].add(url)
    for paper in papers:
        paper["pdf_urls"] = sorted(links[paper["id"]] | links.get(paper["merged_from"], set()))
    return papers
