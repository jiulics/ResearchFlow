"""Paginate CJK and Latin text, retaining the original PDF pages in paired mode."""

import os
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from fastapi import Response
from pypdf import PdfReader, PdfWriter
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer

from .figures import picture


@lru_cache
def font_name():
    path = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "simhei.ttf"
    if path.is_file():
        pdfmetrics.registerFont(TTFont("RFChinese", str(path)))
        return "RFChinese"
    pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))
    return "STSong-Light"


def typeset(
    title: str, text: str, label: str = "研流  ResearchFlow", images: bool = False
) -> bytes:
    target = BytesIO()
    font = font_name()
    doc = SimpleDocTemplate(
        target,
        pagesize=A4,
        title=title,
        author="ResearchFlow",
        leftMargin=52,
        rightMargin=52,
        topMargin=66,
        bottomMargin=58,
    )
    heading = ParagraphStyle(
        "heading",
        fontName=font,
        fontSize=18,
        leading=26,
        textColor="#143565",
        wordWrap="CJK",
        spaceAfter=12,
    )
    body = ParagraphStyle(
        "body",
        fontName=font,
        fontSize=11,
        leading=18,
        textColor="#1c3349",
        wordWrap="CJK",
        spaceAfter=5,
    )

    def footer(canvas, doc):
        canvas.setFillColorRGB(0.25, 0.38, 0.5)
        canvas.setFont(font, 9)
        canvas.drawString(58, 802, label)
        canvas.drawRightString(537, 32, f"ResearchFlow   /   {doc.page}")
        canvas.setStrokeColorRGB(0.80, 0.86, 0.91)
        canvas.line(58, 792, 537, 792)

    story = [Paragraph(escape(title), heading)]
    for line in text.splitlines():
        if images and (item := picture(line)):
            graphic = Image(item[0], width=475, height=540, kind="proportional")
            graphic.keepWithNext = True
            story.extend([graphic, Paragraph(escape(item[1]), body)])
        elif not line.strip():
            story.append(Spacer(1, 6))
        else:
            is_heading = line.startswith("#")
            story.append(
                Paragraph(
                    escape(line.lstrip("# ") if is_heading else line),
                    heading if is_heading else body,
                )
            )
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return target.getvalue()


def translated_pdf(title: str, rows: list, source: bytes | None) -> bytes:
    original = PdfReader(BytesIO(source)) if source else None
    result = PdfWriter()
    result.add_metadata({"/Title": title, "/Author": "ResearchFlow"})
    for row in rows:
        number = row["page"]
        start = len(result.pages)
        if original:
            result.add_page(original.pages[number - 1])
        payload = typeset(
            title,
            row["translated"],
            f"研流    /    原文第 {number} 页    /    {row['language']}译文",
        )
        translated = len(result.pages)
        result.append(PdfReader(BytesIO(payload)), import_outline=False)
        # Printed page numbers and output positions diverge after a long translation.
        label = f"原文第 {number} 页"
        language = f"{row['language']}译文"
        if original:
            entry = result.add_outline_item(label, start)
            result.add_outline_item(language, translated, parent=entry)
        else:
            result.add_outline_item(f"{label} · {language}", translated)
    buffer = BytesIO()
    result.write(buffer)
    return buffer.getvalue()


def attachment(data: str | bytes, ext: str, mime: str):
    return Response(
        data,
        media_type=mime,
        headers={"Content-Disposition": f'attachment; filename="ResearchFlow.{ext}"'},
    )
