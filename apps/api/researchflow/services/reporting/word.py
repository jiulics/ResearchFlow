"""Write real Word headings, paragraphs, editable tables and local figure snapshots."""

import re
from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH as Align
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor
from PIL import Image

from ..figures import asset
from .structure import Block, Span, layout
from .tables import column_widths

WIDTH = 166
INK = "18364D"
TEAL = "096B68"
NON_XML = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\ufffe\uffff]")


def printable(value: str) -> str:
    """Represent control bytes pasted from training logs as visible escapes in Word."""
    return NON_XML.sub(lambda m: ascii(m.group())[1:-1], value)


def shade(target, fill):
    node = OxmlElement("w:shd")
    node.set(qn("w:fill"), fill)
    target.append(node)


def cjk_fonts(doc):
    """Override the template theme so Chinese headings and body use the same font."""
    for name in ("Normal", "Title", "Caption", *(f"Heading {level}" for level in range(1, 7))):
        fonts = doc.styles[name].element.get_or_add_rPr().get_or_add_rFonts()
        fonts.attrib.pop(qn("w:eastAsiaTheme"), None)
        fonts.set(qn("w:eastAsia"), "Microsoft YaHei")


def prepare(title: str):
    doc = Document()
    doc.core_properties.title = title[:255]
    doc.core_properties.author = "ResearchFlow"
    section = doc.sections[0]
    section.page_width, section.page_height = Mm(210), Mm(297)
    section.left_margin = section.right_margin = Mm(22)
    section.top_margin = section.bottom_margin = Mm(23)
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(11)
    normal.font.color.rgb = RGBColor.from_string(INK)
    cjk_fonts(doc)
    normal.paragraph_format.line_spacing = 1.25
    normal.paragraph_format.space_after = Pt(6)
    footer = section.footer.paragraphs[0]
    footer.alignment = Align.RIGHT
    stamp = footer.add_run("ResearchFlow     /     ")
    stamp.font.color.rgb = RGBColor.from_string(TEAL)
    stamp.font.size = Pt(9)
    number = OxmlElement("w:fldSimple")
    number.set(qn("w:instr"), "PAGE")
    footer._p.append(number)
    doc.add_heading(title, 0)
    return doc


def text(p, spans, *, header=False, kind=""):
    for fragment, marks in spans:
        run = p.add_run(printable(fragment))
        if "strong" in marks or header:
            run.bold = True
        if "em" in marks:
            run.italic = True
        if "s" in marks:
            run.font.strike = True
        if "code_inline" in marks or kind == "code":
            run.font.name = "Consolas"
            run.font.size = Pt(10)
        if "math" in marks:
            run.font.name = "Cambria Math"
        if "link" in marks or kind == "quote":
            run.font.color.rgb = RGBColor.from_string(TEAL)
        if kind in ("source", "cell"):
            run.font.size = Pt(9.5)
        if header:
            run.font.color.rgb = RGBColor.from_string("FFFFFF")


def table(doc, block: Block):
    widths = column_widths(block.rows, WIDTH)
    grid = doc.add_table(rows=0, cols=len(widths))
    grid.autofit = False
    grid.style = "Light Shading Accent 1"
    for column, width in zip(grid.columns, widths, strict=True):
        column.width = Mm(width)
    for i, cells in enumerate(block.rows):
        row = grid.add_row()
        if i == 0:
            row._tr.get_or_add_trPr().append(OxmlElement("w:tblHeader"))
        for cell, value, width in zip(row.cells, cells, widths, strict=True):
            cell.width = Mm(width)
            fill = INK if i == 0 else ("EFF5F6" if i % 2 == 0 else "FFFFFF")
            shade(cell._tc.get_or_add_tcPr(), fill)
            p = cell.paragraphs[0]
            p.alignment = {"right": Align.RIGHT, "center": Align.CENTER}.get(
                value.align, Align.LEFT
            )
            p.paragraph_format.space_before = p.paragraph_format.space_after = Pt(4)
            text(p, value.spans, header=i == 0, kind="cell")


def image(doc, block: Block):
    data, _ = asset(block.image)
    with Image.open(BytesIO(data)) as source:
        width = min(WIDTH, 205 * source.width / source.height)
    p = doc.add_paragraph()
    p.alignment = Align.CENTER
    p.paragraph_format.keep_with_next = True
    inline = p.add_run().add_picture(BytesIO(data), width=Mm(width))
    caption = printable(block.spans[0].text)
    inline._inline.docPr.set("descr", caption)
    doc.add_paragraph(caption, style="Caption").alignment = Align.CENTER


def paragraph(doc, block: Block):
    if block.kind in ("heading", "references"):
        p = doc.add_heading(level=block.level)
    elif block.kind == "rule":
        p = doc.add_paragraph("─" * 16)
    else:
        p = doc.add_paragraph()
        if block.level or block.kind == "quote":
            p.paragraph_format.left_indent = Mm(6 * min(block.level or 1, 8))
        if block.kind in ("code", "quote"):
            shade(p._p.get_or_add_pPr(), "F0F6F7")
        if block.kind == "source":
            p.paragraph_format.keep_together = True
        if block.prefix:
            p.paragraph_format.first_line_indent = Mm(-5)
            text(p, [Span(block.prefix)])
    text(p, block.spans, kind=block.kind)


def render(title: str, body: str, refs: list[str]) -> bytes:
    doc = prepare(printable(title))
    for block in layout(body, refs):
        if block.kind == "table":
            table(doc, block)
        elif block.kind == "image":
            image(doc, block)
        else:
            paragraph(doc, block)
    stream = BytesIO()
    doc.save(stream)
    return stream.getvalue()
