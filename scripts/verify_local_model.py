"""Run the workbench against a local chat model, with synthetic papers and CSV only."""

import argparse
import os
import sys
import tempfile
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

from docx import Document
from fastapi.testclient import TestClient
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
PAPERS = {
    "Orchard": [
        "Orchard apples",
        "Both runs use the same validation split and training seed.",
        "Accuracy was 93.5% [12].",
        "We report the energy equation $E=mc^2$ (3).",
    ],
    "Desert": [
        "Desert cactus",
        "Both runs use different validation splits and different seeds.",
    ],
}
READ = "/api/reading/1/1/"


def checked(response):
    response.raise_for_status()
    return response.json()


def synthetic_data(client):
    for name, lines in PAPERS.items():
        data = BytesIO()
        sheet = Canvas(data)
        sheet.setTitle(name)
        for index, line in enumerate(lines):
            sheet.drawString(60, 740 - index * 35, line)
        sheet.save()
        pdf = {"file": (f"{name}.pdf", data.getvalue())}
        checked(client.post("/api/papers/import", files=pdf))
    for name in ("augment", "baseline"):
        payload = (ROOT / "examples" / name / "results.csv").read_bytes()
        meta = dict(name=name, dataset="Orchard-demo", seed="42", evaluation="验证集")
        checked(client.post("/api/runs", files={"file": ("results.csv", payload)}, data=meta))


def answer(client, question, **scope):
    body = dict(question=question, generate=True, **scope)
    result = checked(client.post("/api/assistant", json=body))
    print(result["answer"], flush=True)
    checks = result["details"]["checks"]
    if checks["warnings"]:
        raise RuntimeError("Answer needs review: " + " ".join(checks["warnings"]))
    return result, [result["evidence"][i - 1] for i in checks["references"]]


def check_answers(client):
    result, sources = answer(
        client,
        "只说第100轮两次实验指标的差值，注明数字和两个来源编号。",
        runs=[1, 2],
        metric="metrics/mAP50-95(B)",
    )
    if "0.1166" not in result["answer"] or {s["id"] for s in sources} != {1, 2}:
        raise RuntimeError("The model did not cite both readings and their exact difference")
    _, sources = answer(
        client,
        "果园和沙漠实验的验证集划分和随机种子分别是否相同？请分别列出，按原文引用。",
        papers=[1, 2],
    )
    if {s["id"] for s in sources if "page=1" in s["path"]} != {1, 2}:
        raise RuntimeError("Expected a citation to each of the two synthetic papers")


def check_selected_passage(client):
    from researchflow.services.paper_evidence import paragraph_digest

    page = checked(client.get("/api/reading/1/1/paragraphs/1"))
    item = next((i, p) for i, p in enumerate(page["items"], 1) if "93.5%" in p["original"])
    index, part = item
    digest = paragraph_digest(part["original"])
    result, sources = answer(
        client,
        "所选原文报告的准确率是多少？只给数值、百分号和本次来源编号。",
        reading=dict(
            paper_id=1, version_id=1, page=1, paragraphs=[dict(index=index, digest=digest)]
        ),
    )
    if len(result["evidence"]) != 1 or len(sources) != 1 or "93.5%" not in result["answer"]:
        raise RuntimeError("Expected exactly the highlighted reading and its original percentage")
    if sources[0]["text"] != part["original"] or digest not in sources[0]["path"]:
        raise RuntimeError("The answer does not point back to the selected paragraph")


def check_word(client, row):
    response = client.get(READ + "export", params={"format": "docx", "language": "中文"})
    response.raise_for_status()
    document = Document(BytesIO(response.content))
    pairs = [
        (item.cells[0].text, item.cells[1].text)
        for grid in document.tables
        for item in grid.rows[1:]
    ]
    expected = list(
        zip(row["original"].split("\n\n"), row["translated"].split("\n\n"), strict=True)
    )
    if pairs != expected or not any(row["sha"] in p.text for p in document.paragraphs):
        raise RuntimeError("Word text, paragraph alignment or source SHA-256 changed during export")


def check_translation(client):
    request = {"page": 1, "paragraphs": True, "language": "中文"}
    job = checked(client.post(READ + "translate", json=request))
    until = time.monotonic() + 480
    while time.monotonic() < until:
        info = checked(client.get("/api/work/" + job["id"]))
        if info["state"] == "done":
            break
        if info["state"] in ("failed", "cancelled"):
            raise RuntimeError(info["message"])
        time.sleep(0.25)
    else:
        raise TimeoutError("Translation did not finish in eight minutes")
    row = checked(client.get(READ + "translations"))[0]
    text = row["translated"]
    print(text, flush=True)
    literals = ("$E=mc^2$", "(3)", "93.5%", "[12]")
    if not all(value in text for value in literals) or "⟦" in text:
        raise RuntimeError("Lost a citation, formula or measurement")
    pdf = client.get(READ + "export", params={"format": "paired", "language": "中文"})
    pdf.raise_for_status()
    original, translated = PdfReader(BytesIO(pdf.content)).pages
    if "Orchard apples" not in original.extract_text() or "93.5%" not in translated.extract_text():
        raise RuntimeError("Paired export is missing text")
    check_word(client, row)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--url", default="http://127.0.0.1:11434/v1")
    parser.add_argument("--model", required=True)
    args = parser.parse_args()
    if urlsplit(args.url).hostname not in {"127.0.0.1", "::1", "localhost"}:
        parser.error("This acceptance test only runs against a loopback model")
    with tempfile.TemporaryDirectory(prefix="rf-model-test-") as folder:
        os.environ["RESEARCHFLOW_DB"] = str(Path(folder).resolve() / "isolated.sqlite3")
        from researchflow.main import create_app

        with TestClient(create_app()) as client:
            cfg = dict(
                url=args.url,
                model=args.model,
                glossary="Both runs = 两次实验\nvalidation split = 验证集划分",
            )
            checked(client.put("/api/model", json=cfg))
            checked(client.post("/api/model/check"))
            synthetic_data(client)
            check_selected_passage(client)
            check_answers(client)
            check_translation(client)
    print(
        "Numeric, citation, PDF and bilingual Word checks passed. Review wording against PAPERS in this script."
    )


if __name__ == "__main__":
    main()
