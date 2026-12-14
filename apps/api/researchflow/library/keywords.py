"""Shared, literal metadata search for paginated and legacy library queries."""

import re
from sqlite3 import Connection
from unicodedata import normalize

from .identifiers import identifier

KEYWORDS = """rf_keywords(
  p.title, p.year, p.journal, p.doi, p.arxiv_id, p.url, p.abstract, p.notes,
  (SELECT group_concat(value,' ') FROM json_each(p.authors)),
  (SELECT group_concat(t.name,' ') FROM tags t
   JOIN paper_tags pt ON t.id=pt.tag_id WHERE pt.paper_id=p.id),
  (SELECT group_concat(v.filename,' ') FROM paper_versions v
   WHERE v.paper_id IN (p.id,own.source_id)),
  (SELECT group_concat(a.filename,' ') FROM attachments a
   WHERE a.paper_id IN (p.id,own.source_id))
)"""


def folded(value: str) -> str:
    return normalize("NFKC", value).casefold()


def keyword_predicate(db: Connection, query: str) -> str:
    tokens = re.sub(r"\b(doi|arxiv):\s+(?=\S)", r"\1:", folded(query)).split()
    terms = tuple(dict.fromkeys(identifier(t) or t for t in tokens))

    def matches(*fields) -> bool:
        text = folded(" ".join(str(field) for field in fields if field is not None))
        return all(term in text for term in terms)

    db.create_function("rf_keywords", -1, matches, deterministic=True)
    return KEYWORDS


def author_predicate(db: Connection, author: str) -> str:
    term = folded(author.strip())

    def matches(name: str) -> bool:
        value = folded(name)
        if term in value:
            return True
        # CSL often serializes a person as "family, given".
        family, comma, given = value.partition(",")
        return bool(comma and term in f"{given.strip()} {family.strip()}")

    db.create_function("rf_author", 1, matches, deterministic=True)
    return "EXISTS (SELECT 1 FROM json_each(p.authors) WHERE rf_author(value))"
