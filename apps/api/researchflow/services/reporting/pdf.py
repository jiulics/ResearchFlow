"""Searchable A4 reports with page numbers, bookmarks and repeating table headers."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.platypus import (
    CondPageBreak,
    HRFlowable,
    Image,
    LongTable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
)

from ..figures import asset
from ..output import font_name
from .structure import Block, layout
from .tables import column_widths

INK = "#18364D"
TEAL = "#096B68"
WIDTH = A4[0] - 116


class Report(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        if isinstance(flowable, Paragraph) and flowable.style.name == "heading":
            key = f"section-{self.seq.nextf('headings')}"
            self.canv.bookmarkPage(key)
            self.canv.addOutlineEntry(flowable.getPlainText()[:160], key)


def page(canvas, doc):
    canvas.setFillColor(colors.HexColor(TEAL))
    canvas.setFont(font_name(), 9)
    canvas.drawString(52, 802, "研流    /    ResearchFlow")
    canvas.drawRightString(543, 32, str(doc.page))
    canvas.setStrokeColor(colors.HexColor("#C8DADE"))
    canvas.line(52, 791, 543, 791)


def style(name, size=11, color=INK, **kwargs):
    return ParagraphStyle(
        name,
        fontName=font_name(),
        fontSize=size,
        leading=round(size * 1.56, 1),
        textColor=color,
        wordWrap="CJK",
        spaceAfter=6,
        **kwargs,
    )


def formatted(items, header=False):
    fragments = []
    for text, marks in items:
        value = escape(text).replace("\n", "<br/>")
        if "s" in marks:
            value = f"<strike>{value}</strike>"
        if not header and marks.intersection({"link", "strong", "em", "code_inline"}):
            value = f'<font color="{TEAL}">{value}</font>'
        fragments.append(value)
    return "".join(fragments)


def table(rows):
    align = {"right": TA_RIGHT, "center": TA_CENTER}
    data = []
    for index, row in enumerate(rows):
        cells = []
        for cell in row:
            color = "#FFFFFF" if index == 0 else INK
            appearance = style("data", 9, color, alignment=align.get(cell.align, TA_LEFT))
            cells.append(Paragraph(formatted(cell.spans, index == 0), appearance))
        data.append(cells)
    rules = [
        ("BACKGROUND", (0, 0), (-1, 0), INK),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), ["#FFFFFF", "#EFF5F6"]),
        ("LINEBELOW", (0, -1), (-1, -1), 0.5, "#C8DADE"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    return LongTable(
        data, colWidths=column_widths(rows, WIDTH), style=rules, repeatRows=1, splitInRow=1
    )


def paragraph(block: Block):
    value = escape(block.prefix) + formatted(block.spans)
    if block.kind in ("heading", "references"):
        size = max(12, 18 - block.level)
        appearance = style("heading", size, TEAL, spaceBefore=12, keepWithNext=True)
    elif block.kind == "code":
        appearance = style("code", 9, backColor="#F0F6F7", borderPadding=5, leftIndent=8)
        value = value.expandtabs(4).replace(" ", "&#160;")
    elif block.kind == "quote":
        appearance = style("quote", 10, TEAL, leftIndent=16, rightIndent=16)
    elif block.kind == "source":
        appearance = style("source", 9.5)
    else:
        appearance = style("text", leftIndent=min(block.level, 8) * 12)
    return Paragraph(value, appearance)


def flow(block: Block):
    match block.kind:
        case "table":
            yield table(block.rows)
            yield Spacer(1, 10)
        case "image":
            data, _ = asset(block.image)
            image = Image(BytesIO(data), width=WIDTH, height=540, kind="proportional")
            image.keepWithNext = True
            yield image
            yield Paragraph(formatted(block.spans), style("caption", 9, TEAL, alignment=TA_CENTER))
        case "rule":
            yield HRFlowable(width="100%", color=colors.HexColor("#C8DADE"), spaceAfter=8)
        case _:
            yield paragraph(block)


def render(title: str, body: str, refs: list[str]) -> bytes:
    target = BytesIO()
    doc = Report(
        target,
        pagesize=A4,
        title=title,
        author="ResearchFlow",
        leftMargin=52,
        rightMargin=52,
        topMargin=66,
        bottomMargin=58,
    )
    story = [Paragraph(escape(title), style("title", 21))]
    for block in layout(body, refs):
        if block.kind == "references":
            # Leave room for several related sources when the article ends near a page edge.
            story.append(CondPageBreak(min(340, 80 + 60 * len(refs))))
        story.extend(flow(block))
    doc.build(story, onFirstPage=page, onLaterPages=page)
    return target.getvalue()
