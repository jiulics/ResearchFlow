"""Rank local passages by SQLite FTS5 and sparse term-vector cosine similarity."""

import re
import sqlite3
from collections import Counter
from contextlib import closing
from io import BytesIO
from math import sqrt

from fastapi import HTTPException
from pypdf import PdfReader

from .. import store
from ..library.papers import get_paper
from ..workspace.projects import project
from .database import workspace
from .measurements import measure
from .reading import document, page_text, source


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
    vectors = [Counter(terms(c["label"] + " " + c["text"])) for c in candidates]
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


def literature(paper):
    pid = paper["id"]
    title = paper["title"]
    version = paper["version_id"]
    summary = "\n".join([title, paper["abstract"], paper["notes"], paper["doi"]])
    path = f"/reader/{pid}?version={version}" if version else "/library"
    yield from chunks("paper", pid, title, summary, path)
    if not version:
        return
    doc = document(pid, version)
    reader = PdfReader(BytesIO(source(doc)))
    with workspace() as db:
        notes = db.execute(
            "SELECT page,quote,text FROM annotations WHERE version_id=?", (version,)
        ).fetchall()
    for page in range(1, doc["page_count"] + 1):
        text = page_text(doc, page, reader)["body"]
        text += "".join(f"\n{quote} {note}" for n, quote, note in notes if n == page)
        yield from chunks(
            "paper", pid, f"{title} · PDF #{version} 第 {page} 页", text, path + f"&page={page}"
        )


def selection(data, group):
    papers = list(dict.fromkeys(data.papers))
    runs = list(dict.fromkeys(data.runs))
    if group:
        if group["deleted_at"]:
            raise HTTPException(422, "所选项目已移入回收站")
        if set(papers) - set(group["paper_ids"]) or set(runs) - set(group["run_ids"]):
            raise HTTPException(422, "所选资料超出该项目范围")
        if not {"papers", "runs"}.intersection(data.model_fields_set):
            return group["paper_ids"], group["run_ids"]
    return papers, runs


def collect(data):
    with workspace() as db:
        group = project(db, data.project_id) if data.project_id else None
        selected, run_ids = selection(data, group)
        all_data = not (group or data.papers or data.runs or data.training_log.strip())
        papers = [
            get_paper(db, r[0])
            for r in db.execute("SELECT id FROM papers WHERE deleted_at IS NULL")
            if all_data or r[0] in selected
        ]
        runs = [s["id"] for s in store.summaries(db)] if all_data else run_ids
        results = [
            item
            for key in runs
            for item in measure(db, key, data.metric)
            if not all_data or item["reading"]["epoch"] is not None
        ]
        docs = db.execute(
            "SELECT id,kind,title,body FROM documents WHERE ? OR project_id=?",
            (all_data, data.project_id),
        ).fetchall()
    candidates = [c for paper in papers for c in literature(paper)]
    for key, kind, title, body in docs:
        route = "/knowledge" if kind == "note" else "/reports"
        candidates.extend(chunks(kind, key, title, body, route + f"?id={key}"))
    if selected:
        # Reserve one result per selected paper before filling the remaining slots.
        ranked = rank(data.question, candidates, len(candidates))
        first = {}
        for item in ranked:
            if item["kind"] == "paper":
                first.setdefault(item["id"], item)
        chosen = list(first.values())[:8]
        chosen.extend(item for item in ranked if len(chosen) < 8 and item not in chosen)
    else:
        chosen = rank(data.question, candidates, 8)
    return (rank(data.question, results, 8) if all_data else results[:8]) + chosen
