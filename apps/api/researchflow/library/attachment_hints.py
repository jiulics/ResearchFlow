"""Read only basename hints from bibliographies and identifiers from an uploaded PDF."""

import re
from pathlib import PureWindowsPath
from urllib.parse import unquote

from pypdf import PdfReader

from .identifiers import ARXIV, DOI, arxiv_key, doi_key

DOI_MARKER = re.compile(
    r"(?:\bdoi\s*:\s*|https?://(?:dx\.)?doi\.org/)(10\.\d{4,9}/[^\s<>\"?#]+)", re.I
)
ARXIV_MARKER = re.compile(
    rf"(?:\barxiv\s*:\s*|https?://(?:www\.)?arxiv\.org/(?:pdf|abs)/)({ARXIV.pattern})(?!\w)",
    re.I,
)
REFERENCES = re.compile(r"(?im)^\s*(?:references|bibliography|参考文献)\s*$")


def _pdf_name(raw: str) -> str:
    # Zotero BibTeX uses "description:path:mime". A path is never resolved or opened.
    value = re.sub(r":application/pdf\s*$", "", raw.strip(), flags=re.I)
    value = re.sub(r"\\([_%&#:;{}])", r"\1", value)
    name = PureWindowsPath(unquote(value)).name.rsplit(":", 1)[-1].strip()
    return name if name.lower().endswith(".pdf") else ""


def attachment_names(entry: dict) -> list[str]:
    names = {}
    for key in ("file", "attachments", "file_attachments1", "file_attachments2"):
        values = entry.get(key) or []
        for item in values if isinstance(values, list) else [values]:
            if isinstance(item, dict):
                item = item.get("filename") or item.get("path") or item.get("localPath")
            if not isinstance(item, str):
                continue
            paths = re.split(r"(?<!\\);", item) if key == "file" else [item]
            for path in paths:
                if name := _pdf_name(path):
                    names[name] = None
    return list(names)


def _header(reader: PdfReader) -> str:
    try:
        text = reader.pages[0].extract_text()[:2500]
    except Exception:
        # A PDF can be readable despite broken font mappings. Metadata still works.
        return ""
    return REFERENCES.split(text, maxsplit=1)[0]


def pdf_identifiers(reader: PdfReader, filename: str) -> tuple[list[str], list[str]]:
    metadata = reader.metadata or {}
    fields = [str(metadata.get(key, "")) for key in ("/Title", "/Subject", "/Keywords")]
    text = "\n".join([*fields, _header(reader)])
    dois = set()
    arxiv_ids = set()
    for value in (str(metadata.get("/DOI", "")), *fields):
        if DOI.fullmatch(key := doi_key(value)):
            dois.add(key)
    for value in (str(metadata.get("/arXiv", "")), PureWindowsPath(filename).stem, *fields):
        if ARXIV.fullmatch(key := arxiv_key(value)):
            arxiv_ids.add(key)
    for match in DOI_MARKER.finditer(text):
        doi = unquote(match[1]).rstrip(".,;，。").lower()
        if doi.endswith(")") and doi.count(")") > doi.count("("):
            doi = doi[:-1]
        if DOI.fullmatch(doi):
            dois.add(doi)
    arxiv_ids.update(match[1] for match in ARXIV_MARKER.finditer(text))
    return sorted(dois), sorted(arxiv_ids)
