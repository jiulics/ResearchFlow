"""Find relevant pages using saved translations, then cite the actual PDF text."""

from collections import defaultdict
from functools import partial
from hashlib import sha256
from unicodedata import normalize
from urllib.parse import urlencode

from .database import workspace
from .paragraphs import paragraphs
from .reading import document, open_reader, page_texts
from .retrieval import chunks, terms
from .translation_sources import NativePages, matches, native_words


def page_notes(doc: dict):
    notes = defaultdict(list)
    hints = defaultdict(dict)
    with workspace() as db:
        for page, quote, note in db.execute(
            "SELECT page,quote,text FROM annotations WHERE version_id=?", (doc["id"],)
        ):
            notes[page].append(f"{quote} {note}".strip())
        for row in db.execute(
            """SELECT page,language,original,translated FROM translations WHERE sha=?
               ORDER BY updated_at DESC,rowid DESC""",
            (doc["sha256"],),
        ):
            hints[row[0]].setdefault(row[1], (row[2], row[3]))
        ocr_pages = {
            row[0]
            for row in db.execute(
                "SELECT page FROM paper_text WHERE sha=? AND ocr=1", (doc["sha256"],)
            )
        }
    return notes, hints, ocr_pages


def matching_translations(body, versions, *, ocr=False, native=None):
    # A saved translation from an earlier OCR revision must not influence this page.
    for language, (original, translated) in versions.items():
        if not matches(original, body, ocr, native):
            continue
        inputs, outputs = original.split("\n\n"), translated.split("\n\n")
        if len(inputs) == len(outputs):
            yield from ((language, src, dst) for src, dst in zip(inputs, outputs, strict=True))
        else:
            yield language, body, translated


def literature(paper):
    pid, title, version = paper["id"], paper["title"], paper["version_id"]
    path = f"/reader/{pid}?version={version}" if version else "/library"
    if version:
        doc = document(pid, version)
        notes, hints, ocr_pages = page_notes(doc)
        layouts = NativePages(doc)
        for page, body in page_texts(doc).items():
            label = f"{title} · PDF #{version} 第 {page} 页"
            url = path + f"&page={page}"
            pairs = list(
                matching_translations(
                    body,
                    hints[page],
                    ocr=page in ocr_pages,
                    native=partial(layouts.paragraphs, page),
                )
            )
            indexed = [(native_words(pair[1]), pair) for pair in pairs]
            for part in chunks("paper", pid, label, body, url):
                snippet = native_words(part["text"]) if indexed else ""
                selected = [pair for key, pair in indexed if key and key in snippet]
                part["_hint"] = " ".join(p[2] for p in selected)
                part["_location"] = (doc, page, selected)
                yield part
            for note in notes[page]:
                yield from chunks("paper", pid, label + " · 批注", note, url)
    summary = "\n".join([title, paper["abstract"], paper["notes"], paper["doi"]])
    yield from chunks("paper", pid, title, summary, path)


def best_passage(items, chunk, pairs, tokens):
    best, score = None, 0
    for index, item in enumerate(items, 1):
        raw = item["original"]
        canonical = native_words(raw)
        if not canonical or canonical not in chunk:
            continue
        hits = len(tokens.intersection(terms(raw)))
        language = "中文"
        for lang, original, translated in pairs:
            if native_words(original) != canonical:
                continue
            overlap = len(tokens.intersection(terms(translated)))
            if overlap > hits:
                hits, language = overlap, lang
        if hits > score or (len(items) == 1 and chunk == canonical):
            best, score = (index, raw, language), hits
    return best


def paragraph_digest(raw):
    canonical = " ".join(normalize("NFC", raw).split())
    return sha256(canonical.encode()).hexdigest()


def add_anchor(entry, target, page, doc):
    index, raw, language = target
    query = urlencode(
        dict(
            version=doc["id"],
            paragraph=index,
            digest=paragraph_digest(raw),
            language=language,
            page=page,
        )
    )
    entry["path"] = f"/reader/{doc['paper_id']}?{query}"
    entry["label"] += f" · 第 {index} 段"
    entry["text"] = raw


def locate(question, chosen):
    """Resolve layout only for the few top-ranked hits. Never send index hints to a model."""
    by_document = defaultdict(list)
    for entry in chosen:
        entry.pop("_hint", None)
        if location := entry.pop("_location", None):
            doc, page, pairs = location
            by_document[doc["id"]].append((entry, doc, page, pairs))

    tokens = set(terms(question))
    for references in by_document.values():
        reader = open_reader(references[0][1])
        layouts = {}
        for entry, doc, page, pairs in references:
            if page not in layouts:
                layouts[page] = paragraphs(doc, page, reader)["items"]
            target = best_passage(layouts[page], native_words(entry["text"]), pairs, tokens)
            if target:
                add_anchor(entry, target, page, doc)
