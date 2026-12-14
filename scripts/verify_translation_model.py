"""Exercise project terms, corrected scans, translation search and gap filling on a local model."""

import time
from hashlib import sha256
from io import BytesIO

from reportlab.pdfgen.canvas import Canvas

FIRST = "The carrier frequency was 4.8 GHz [13].\n\nThe coefficient R² was 0.91 after calibration."
SECOND = "We obtained an accuracy of 93.5 ± 0.4% [14].\n\nThe normalized error was 1.2 × 10⁻³."


def checked(response):
    response.raise_for_status()
    return response.json()


def translate(client, base, request):
    job = checked(client.post(base + "translate", json=request))
    until = time.monotonic() + 480
    while time.monotonic() < until:
        info = checked(client.get("/api/work/" + job["id"]))
        if info["state"] == "done":
            return info["result"]
        if info["state"] in ("failed", "cancelled"):
            raise RuntimeError(info["message"])
        time.sleep(0.25)
    raise TimeoutError("Translation did not finish in eight minutes")


def prepare(client):
    data = BytesIO()
    sheet = Canvas(data)
    sheet.setTitle("Synthetic calibration")
    sheet.showPage()
    sheet.showPage()
    sheet.save()
    pdf = {"file": ("calibration.pdf", data.getvalue())}
    paper = checked(client.post("/api/papers/import", files=pdf))
    base = f"/api/reading/{paper['id']}/{paper['version_id']}/"
    for number, text in enumerate((FIRST, SECOND), 1):
        checked(client.put(base + "pages/" + str(number), json={"body": text}))
    body = {"name": "Calibration", "paper_ids": [paper["id"]]}
    project = checked(client.post("/api/projects", json=body))["id"]
    path = f"/api/glossaries/{project}"
    current = checked(client.get(path, params={"editing": True, "paper_id": paper["id"]}))
    terms = {
        "body": "\ufeffcarrier frequency\t载波频率\r\nnormalized error\t归一化误差\r\n",
        "expected_revision": current["revision"],
        "paper_id": paper["id"],
    }
    if checked(client.put(path, json=terms))["body"] != terms["body"]:
        raise RuntimeError("Project TSV changed")
    return base, project


def read_pages(client, base, project):
    params = {"editing": True, "project_id": project}
    return checked(client.get(base + "translations", params=params))


def search(client, project, query):
    payload = {"source": "translation", "filters": {"project": project}, "q": query}
    return checked(client.post("/api/papers/fulltext/search", json=payload))


def verify_literals(client, project, page, text, expected):
    print(f"Page {page}: {text}", flush=True)
    for literal in expected:
        if text.count(literal) != 1:
            raise RuntimeError(f"Check page {page} for {literal}")
    hits = search(client, project, expected[0])
    (item,) = hits["items"]
    if item["page"] != page or item["translation_hash"] != sha256(text.encode()).hexdigest():
        raise RuntimeError("Search did not return the saved translation with its exact hash")


def check_gap_filling(client):
    base, project = prepare(client)
    request = dict(page=1, paragraphs=True, project_id=project, all_pages=True, fill_missing=True)
    result = translate(client, base, request)
    if result != {"empty": [], "preserved": 0, "rejected": []}:
        raise RuntimeError(f"Incomplete translation: {result}")
    first, second = read_pages(client, base, project)
    verify_literals(client, project, 1, first["translated"], ("4.8 GHz", "[13]", "R²", "0.91"))
    verify_literals(client, project, 2, second["translated"], ("1.2 × 10⁻³", "93.5 ± 0.4%", "[14]"))

    corrected = first["translated"] + "\n\n人工校订"
    revision = dict(
        project_id=project,
        expected_revision=first["revision"],
        fingerprint=first["fingerprint"],
        translated=corrected,
    )
    checked(client.put(base + "translations/1", json=revision))
    replacement = SECOND.replace("93.5", "92.3")
    checked(client.put(base + "pages/2", json={"body": replacement}))
    stale = search(client, project, "93.5")
    if stale["total"] or stale["coverage"]["stale"] != 1:
        raise RuntimeError("Found an outdated translation")
    result = translate(client, base, request)
    if result != {"empty": [], "preserved": 1, "rejected": []}:
        raise RuntimeError(f"Expected exactly one corrected page to be preserved: {result}")
    first, second = read_pages(client, base, project)
    if first["translated"] != corrected:
        raise RuntimeError("The manual correction was overwritten")
    verify_literals(client, project, 2, second["translated"], ("92.3 ± 0.4%", "1.2 × 10⁻³", "[14]"))
    print("Updated one stale page. Exact search hashes and the manual edit survived.", flush=True)
