"""Versioned paragraph layout for close reading. No schema or OCR cache changes."""

import re
from io import BytesIO

from fastapi import HTTPException
from pypdf import PdfReader

from .columns import Block, extract, ordered_blocks, two_columns
from .database import workspace
from .reading import check_page, source


def as_text(text: str, layout: str):
    parts = re.split(r"\n\s*\n", text.strip())
    items = [{"original": s.strip(), "column": "body", "rects": []} for s in parts if s.strip()]
    return {"layout": layout, "items": items}


def rectangle(block: Block, width: float, height: float):
    x = max(block.x / width, 0)
    y = max(1 - (block.y + 0.86 * block.size) / height, 0)
    w = min(block.width / width, 1 - x)
    h = min(1.15 * block.size / height, 1 - y)
    if w <= 0 or h <= 0:
        return []
    return [[x, y, w, h]]


def separate(a: Block, b: Block) -> bool:
    if a.column != b.column:
        return True
    size = max(a.size, b.size)
    gap = a.y - b.y
    if abs(a.size - b.size) > 0.2 * size or gap > 1.65 * size or gap < -0.7 * size:
        return True
    if b.x - a.x > size and gap > 0.6 * size:
        return True
    return bool(re.match(r"^(?:\$\$|\\\[|\\begin\{|Fig\.\s|Table\s)", b.text))


def layout(page):
    width, height = float(page.cropbox.width), float(page.cropbox.height)
    natural, blocks = extract(page)
    if not blocks:
        return as_text(natural, "text")
    double = two_columns(blocks, width, height)
    blocks = ordered_blocks(blocks, width) if double else sorted(blocks, key=lambda x: (-x.y, x.x))
    items = []
    prev = None
    for block in blocks:
        rects = rectangle(block, width, height)
        if not prev or separate(prev, block):
            items.append({"original": block.text, "column": block.column, "rects": rects})
        else:
            gap = "" if prev.text.endswith("-") else " "
            items[-1]["original"] += gap + block.text
            items[-1]["rects"].extend(rects)
        prev = block
    return {"layout": "double" if double else "single", "items": items}


def paragraphs(doc, page, reader=None):
    check_page(doc, page)
    with workspace() as db:
        ocr = db.execute(
            "SELECT body FROM paper_text WHERE sha=? AND page=? AND ocr=1", (doc["sha256"], page)
        ).fetchone()
    if ocr:
        return as_text(ocr[0], "ocr")
    try:
        reader = reader or PdfReader(BytesIO(source(doc)))
        return layout(reader.pages[page - 1])
    except Exception as exc:
        raise HTTPException(422, "无法提取段落，请在文字面板进行本地 OCR。") from exc


def originals(doc, page, reader):
    parts = paragraphs(doc, page, reader)["items"]
    return "\n\n".join(item["original"] for item in parts)
