"""Rank local passages by SQLite FTS5 and sparse term-vector cosine similarity."""

import re
from collections import Counter
from io import BytesIO
from math import sqrt
from urllib.parse import urlencode

from pypdf import PdfReader

from .. import store
from ..library.papers import get_paper
from ..workspace.projects import project
from .database import workspace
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
    with workspace() as db:
        db.execute("DELETE FROM research_index")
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


def measurements(db, key, metric):
    run = store.summary(db, key)
    if not run["metrics"]:
        return []
    if metric and metric not in run["metrics"]:
        return []
    field = metric or next(
        (m for m in run["metrics"] if "map50-95" in m.lower()), run["metrics"][0]
    )
    values = [
        (row["values"][field], row["epoch"], row["line"])
        for row in store.observations(db, run)
        if row["values"][field] is not None
    ]
    if not values:
        return []

    def describe(row):
        return f"{row[0]} (epoch {row[1]}, 记录 {row[2]})"

    label = f"{run['name']} · {field}"
    text = (
        f"{run['filename']} · SHA-256 {run['sha256']}\n"
        f"数据集 {run['dataset']}，种子 {run['seed']}，评估 {run['evaluation']}\n"
        f"{field} 有效记录 {len(values)}，最大 {describe(max(values))}，"
        f"最小 {describe(min(values))}，最后有效值 {describe(values[-1])}"
    )
    params = urlencode({"run": key, "metric": field, "epoch": values[-1][1]})
    return [dict(kind="run", id=key, label=label, text=text, path="/experiments?" + params)]


def collect(data):
    with workspace() as db:
        group = project(db, data.project_id) if data.project_id else None
        all_data = not (group or data.papers or data.runs or data.training_log.strip())
        papers = [
            get_paper(db, r[0])
            for r in db.execute("SELECT id FROM papers WHERE deleted_at IS NULL")
            if all_data or r[0] in data.papers
        ]
        runs = [s["id"] for s in store.summaries(db)] if all_data else data.runs
        results = [item for key in runs for item in measurements(db, key, data.metric)]
        docs = db.execute(
            "SELECT id,kind,title,body FROM documents WHERE ? OR project_id=?",
            (all_data, data.project_id),
        ).fetchall()
    candidates = [c for paper in papers for c in literature(paper)]
    for key, kind, title, body in docs:
        route = "/knowledge" if kind == "note" else "/reports"
        candidates.extend(chunks(kind, key, title, body, route + f"?id={key}"))
    if data.papers:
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
    return rank(data.question, results, 8) + chosen
