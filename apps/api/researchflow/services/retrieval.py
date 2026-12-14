"""Rank request-local passages and bilingual search hints by FTS5 and term similarity."""

import re
import sqlite3
from collections import Counter
from contextlib import closing
from math import sqrt


def terms(text):
    words = re.findall(r"[a-z0-9]+|[\u3400-\u9fff]+", text.lower())
    for word in words:
        if word[0].isascii() or len(word) == 1:
            yield word
        else:
            for i in range(len(word) - 1):
                yield word[i : i + 2]


def rank(query, candidates, limit=10):
    if not candidates:
        return []
    tokens = list(dict.fromkeys(terms(query)))[:64]
    vectors = [
        Counter(terms(c["label"] + " " + c["text"] + " " + c.get("_hint", ""))) for c in candidates
    ]
    # A request-local index never retains text from papers removed from the library.
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE VIRTUAL TABLE research_index USING fts5(ref UNINDEXED,content)")
        db.executemany(
            "INSERT INTO research_index VALUES(?,?)",
            ((i, " ".join(v.elements())) for i, v in enumerate(vectors)),
        )
        matches = db.execute(
            "SELECT ref FROM research_index WHERE research_index MATCH ? ORDER BY rank",
            (" OR ".join(f'"{t}"' for t in tokens) or '"empty"',),
        )
        scores = {row[0]: 1 / (i + 1) for i, row in enumerate(matches)}

    def score(i):
        vector = vectors[i]
        length = sqrt(sum(x * x for x in vector.values()) * len(tokens)) or 1
        return sum(vector[t] for t in tokens) / length + scores.get(i, 0) * 0.1

    order = sorted(range(len(candidates)), key=score, reverse=True)
    return [candidates[i] for i in order[:limit]]


def chunks(kind, key, label, text, path):
    for start in range(0, len(text), 1000):
        yield dict(kind=kind, id=key, label=label, text=text[start : start + 1100], path=path)
