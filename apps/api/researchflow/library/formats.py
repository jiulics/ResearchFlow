"""Convert bibliography metadata without following file or attachment paths."""

import json
import re

import bibtexparser
import rispy

from .identifiers import from_source_link
from .models import PaperData


def year(value) -> int | None:
    match = re.search(r"(?<!\d)([12][0-9]{3})(?!\d)", str(value))
    return int(match[0]) if match else None


def author_name(person: str | dict) -> str:
    if isinstance(person, str):
        return person
    last = person.get("family") or person.get("lastName")
    first = person.get("given") or person.get("firstName")
    return person.get("literal") or person.get("name") or ", ".join(p for p in [last, first] if p)


def fields(entry: dict) -> tuple[PaperData, list[str]]:
    authors = (
        entry.get("author")
        or entry.get("authors")
        or entry.get("creators")
        or entry.get("first_authors")
        or []
    )
    if isinstance(authors, str):
        authors = re.split(r"\s+and\s+", authors, flags=re.IGNORECASE)
    authors = [
        author_name(a)
        for a in authors
        if not isinstance(a, dict) or a.get("creatorType", "author") == "author"
    ]
    tags = entry.get("tags") or entry.get("keywords") or entry.get("keyword") or []
    if isinstance(tags, str):
        tags = re.split("[;,；，、]", tags)
    tags = [t.get("tag", "") if isinstance(t, dict) else t for t in tags]
    notes = entry.get("notes") or entry.get("note") or ""
    if isinstance(notes, list):
        notes = "\n".join(str(n.get("note", "") if isinstance(n, dict) else n) for n in notes)
    raw_year = (
        entry.get("year")
        or entry.get("issued")
        or entry.get("date")
        or entry.get("publication_year")
    )
    journal = entry.get("journal") or entry.get("journal_name") or entry.get("alternate_title3")
    journal = (
        journal
        or entry.get("container-title")
        or entry.get("publicationTitle")
        or entry.get("secondary_title")
    )
    arxiv = entry.get("arxiv_id") or entry.get("eprint") or entry.get("custom1")
    link = entry.get("url") or entry.get("URL") or (entry.get("urls") or [""])[0]
    link_doi, link_arxiv = from_source_link(link)
    data = PaperData(
        title=entry.get("title") or entry.get("primary_title"),
        authors=authors,
        year=year(raw_year),
        doi=entry.get("DOI") or entry.get("doi") or link_doi,
        arxiv_id=arxiv or link_arxiv,
        journal=journal or "",
        abstract=entry.get("abstract") or entry.get("abstractNote") or "",
        url=link.strip(),
        notes=notes,
    )
    return data, list(dict.fromkeys(t.strip() for t in tags if t and t.strip()))


def raw_entries(filename: str, content: bytes) -> list[dict]:
    text = content.decode("utf-8-sig")
    suffix = filename.lower().rsplit(".", 1)[-1]
    if suffix in {"bib", "bibtex"}:
        parser = bibtexparser.bparser.BibTexParser(common_strings=True)
        parser.ignore_nonstandard_types = False
        entries = bibtexparser.loads(text, parser=parser).entries
    elif suffix == "ris":
        entries = rispy.loads(text, list_tags=[*rispy.LIST_TYPE_TAGS, "L1", "L2"])
    elif suffix == "json":
        entries = json.loads(text)
        if isinstance(entries, dict):
            entries = entries.get("items", [entries])
    else:
        raise ValueError("仅支持 BibTeX、RIS 及 JSON 书目")
    if not isinstance(entries, list) or not entries:
        raise ValueError("没有可导入的书目")
    return entries


def decode(filename: str, content: bytes) -> list[tuple[PaperData, list[str]]]:
    return [fields(item) for item in raw_entries(filename, content)]


def _csl(item: dict) -> dict:
    result = {
        "type": "article-journal",
        "id": str(item["id"]),
        "title": item["title"],
        "author": [{"literal": a} for a in item["authors"]],
        "container-title": item["journal"],
        "abstract": item["abstract"],
        "DOI": item["doi"],
        "URL": item["url"],
        "note": item["notes"],
        "keyword": ", ".join(item["tags"]),
        "arxiv_id": item["arxiv_id"],
    }
    if item["year"]:
        result["issued"] = {"date-parts": [[item["year"]]]}
    return result


def _bib(item: dict) -> dict:
    values = {
        "ENTRYTYPE": "article",
        "ID": "ref" + str(item["id"]),
        "title": item["title"],
        "author": " and ".join(item["authors"]),
        "year": str(item["year"] or ""),
        "journal": item["journal"],
        "abstract": item["abstract"],
        "doi": item["doi"],
        "url": item["url"],
        "note": item["notes"],
        "keywords": ", ".join(item["tags"]),
        "eprint": item["arxiv_id"],
    }
    return {k: v for k, v in values.items() if v}


def _ris(item: dict) -> dict:
    values = {
        "type_of_reference": "JOUR",
        "title": item["title"],
        "authors": item["authors"],
        "year": str(item["year"] or ""),
        "journal_name": item["journal"],
        "abstract": item["abstract"],
        "doi": item["doi"],
        "custom1": item["arxiv_id"],
        "urls": [item["url"]] if item["url"] else [],
        "keywords": item["tags"],
        "notes": [item["notes"]] if item["notes"] else [],
    }
    return {k: v for k, v in values.items() if v}


def encode(items: list[dict], kind: str) -> tuple[str, str]:
    if kind == "ris":
        return rispy.dumps([_ris(item) for item in items]), "ris"
    if kind == "bibtex":
        db = bibtexparser.bibdatabase.BibDatabase()
        db.entries = [_bib(item) for item in items]
        return bibtexparser.dumps(db), "bib"
    return json.dumps([_csl(item) for item in items], ensure_ascii=False, indent=2), "json"
