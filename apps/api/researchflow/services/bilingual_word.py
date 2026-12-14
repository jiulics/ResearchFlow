"""Generate an editable, two-column reading copy with page-level provenance."""

import re
from io import BytesIO

from docx.oxml import OxmlElement
from docx.shared import Mm, Pt, RGBColor

from .reporting.word import INK, TEAL, WIDTH, prepare, printable, shade
from .translation_sources import NativePages, paragraph_text

DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


def aligned_rows(page: dict, layouts: NativePages) -> list[tuple[str, str]]:
    original, translation = page["original"], page["translated"]
    left, right = (re.split(r"\r?\n[ \t]*\r?\n", value) for value in (original, translation))
    if len(left) == len(right) > 1 and all(part.strip() for part in (*left, *right)):
        canonical = paragraph_text(original) if page["ocr"] else layouts.paragraphs(page["page"])
        if original == canonical:
            return list(zip(left, right, strict=True))
    return [(original, translation)]


def provenance(doc, paper, count, language):
    heading = doc.add_paragraph()
    heading.paragraph_format.keep_with_next = True
    run = heading.add_run(
        f"双语阅读    /    {language}    ·    收录 {count} 页    ·    原文共 {paper['page_count']} 页"
    )
    run.bold = True
    run.font.color.rgb = RGBColor.from_string(TEAL)
    source = doc.add_paragraph()
    source.paragraph_format.keep_with_next = True
    source.add_run(f"PDF 版本 ID {paper['id']}    ·    SHA-256    ").font.size = Pt(8.5)
    digest = source.add_run(paper["sha256"])
    digest.font.size = Pt(8.5)
    digest.font.name = "Consolas"
    digest.font.color.rgb = RGBColor.from_string("506373")


def add_row(grid, values, index):
    row = grid.add_row()
    brief = max(map(len, values)) <= 80 and not any("\n" in value for value in values)
    numeric = all(re.fullmatch(r"[0-9.,+%−–-]{1,15}", value.strip()) for value in values)
    padding = Pt(1.5 if numeric else 3 if brief and index else 5)
    if brief:
        row._tr.get_or_add_trPr().append(OxmlElement("w:cantSplit"))
    if not index:
        row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
    fill = INK if not index else ("F1F6F7" if index % 2 else "FFFFFF")
    for cell, value in zip(row.cells, values, strict=True):
        cell.width = Mm(WIDTH / 2)
        shade(cell._tc.get_or_add_tcPr(), fill)
        p = cell.paragraphs[0]
        p.paragraph_format.space_before = p.paragraph_format.space_after = padding
        p.paragraph_format.line_spacing = 1.08 if brief else 1.2
        p.paragraph_format.keep_with_next = not index
        run = p.add_run(printable(value))
        run.font.size = Pt(10 if numeric else 10.5)
        if not index:
            run.bold = True
            run.font.color.rgb = RGBColor.from_string("FFFFFF")


def add_page(doc, row, language, layouts):
    pairs = aligned_rows(row, layouts)
    mode = f"按段对照 · {len(pairs)} 段" if len(pairs) > 1 else "整页对照"
    origin = " · OCR / 校订文本" if row["ocr"] else ""
    title = doc.add_heading(f"原文第 {row['page']} 页    /    {mode}{origin}", level=1)
    title.paragraph_format.space_before = Pt(10)
    title.paragraph_format.space_after = Pt(8)
    title.runs[0].font.size = Pt(14)
    title.runs[0].font.color.rgb = RGBColor.from_string(INK)
    grid = doc.add_table(rows=0, cols=2)
    grid.autofit = False
    add_row(grid, (f"原文    /    p. {row['page']}", language + "译文"), 0)
    for index, pair in enumerate(pairs, 1):
        add_row(grid, pair, index)


def bilingual_word(paper: dict, rows: list[dict], language: str) -> bytes:
    doc = prepare(printable(paper["title"]))
    doc.sections[0].top_margin = doc.sections[0].bottom_margin = Mm(19)
    doc.paragraphs[0].paragraph_format.space_after = Pt(7)
    provenance(doc, paper, len(rows), language)
    layouts = NativePages(paper)
    for row in rows:
        add_page(doc, row, language, layouts)
    data = BytesIO()
    doc.save(data)
    return data.getvalue()
