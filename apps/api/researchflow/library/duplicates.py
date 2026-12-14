"""Candidate generation only. Different identifiers stay separate, even with equal titles."""

from collections import defaultdict
from difflib import SequenceMatcher
from sqlite3 import Connection
from unicodedata import normalize


def title_key(title: str) -> str:
    return "".join(c for c in normalize("NFKC", title).casefold() if c.isalnum())


def similarity(a: dict, b: dict) -> float:
    for field in ("doi", "arxiv_id"):
        if a[field] and b[field] and a[field].casefold() != b[field].casefold():
            return 0
    x, y = title_key(a["title"]), title_key(b["title"])
    if not x or not y:
        return 0
    if x == y:
        return 1
    if min(len(x), len(y)) < 8 or min(len(x), len(y)) / max(len(x), len(y)) < 0.8:
        return 0
    if a["year"] and b["year"] and abs(a["year"] - b["year"]) > 1:
        return 0
    matching = SequenceMatcher(None, x, y)
    if matching.quick_ratio() < 0.88:
        return 0
    score = matching.ratio()
    return score if score >= 0.88 else 0


def candidates(db: Connection, limit: int = 60) -> list[dict]:
    rows = db.execute("""SELECT id,title,year,doi,arxiv_id FROM papers p
        WHERE deleted_at IS NULL AND id NOT IN (SELECT keep_id FROM paper_merges)
        ORDER BY id DESC""")
    buckets = defaultdict(list)
    result = []
    for row in rows:
        paper = dict(row)
        title = title_key(paper["title"])
        probes = (("first", title[:5]), ("last", title[-5:]))
        pool = {p["id"]: p for probe in probes for p in buckets[probe][-40:]}
        for other in pool.values():
            if score := similarity(paper, other):
                result.append(
                    {"first": other["id"], "second": paper["id"], "score": round(score, 3)}
                )
                if len(result) >= limit:
                    return result
        for probe in probes:
            buckets[probe].append(paper)
    return result
