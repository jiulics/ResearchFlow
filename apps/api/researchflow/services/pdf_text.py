"""Use the existing plot font for Latin prose and symbols absent from Windows SimHei."""

from collections.abc import Iterator
from functools import lru_cache
from itertools import groupby
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.textsplit import dumbSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph


@lru_cache
def scientific_font() -> TTFont:
    from matplotlib import get_data_path

    font = TTFont("RFScientific", str(Path(get_data_path()) / "fonts/ttf/DejaVuSans.ttf"))
    pdfmetrics.registerFont(font)
    return font


def marked_text(text: str, font: TTFont) -> str:
    chunks = []
    for latin, chars in groupby(text, key=lambda char: ord(char) in font.face.charToGlyph):
        content = escape("".join(chars))
        chunks.append(f'<font name="{font.fontName}">{content}</font>' if latin else content)
    return "".join(chunks)


def flow(text: str, style: ParagraphStyle, width: float) -> Iterator[Paragraph]:
    font = scientific_font()
    glyphs = font.face.charToGlyph
    if all(ord(char) in glyphs for char in text):
        # Western layout keeps spaces between wrapped lines when a paragraph spans pages.
        latin = ParagraphStyle(style.name, parent=style, fontName=font.fontName, wordWrap=None)
        yield Paragraph(escape(text), latin)
        return

    # Measure mixed lines once. Rewrapping rich CJK text at every page break inserts
    # spaces into terms and formulas that used to cross a line boundary.
    widths = {
        char: pdfmetrics.stringWidth(
            char, font.fontName if ord(char) in glyphs else style.fontName, style.fontSize
        )
        for char in set(text)
    }
    lines = dumbSplit(text, [widths[char] for char in text], width)
    wrapped = ParagraphStyle(style.name, parent=style, spaceAfter=0)
    for index, (_, line) in enumerate(lines, 1):
        yield Paragraph(marked_text(line, font), style if index == len(lines) else wrapped)
