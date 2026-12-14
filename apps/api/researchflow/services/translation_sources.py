"""Compare saved source text with the current OCR or the PDF's native reading order."""

import re
from collections import Counter
from collections.abc import Callable
from unicodedata import normalize

from fastapi import HTTPException

from . import reading
from .paragraphs import as_text, layout


def paragraph_text(ocr: str) -> str:
    return "\n\n".join(item["original"] for item in as_text(ocr, "ocr")["items"])


def native_words(text: str) -> str:
    # The layout reader joins hyphens at line breaks. Keep actual word boundaries.
    lines = re.sub(r"(?<=-)[ \t]*[\r\n]+\s*", "", normalize("NFC", text))
    return " ".join(lines.split())


class NativePages:
    """Open a document at most once and reuse the last page for all its languages."""

    def __init__(self, doc: dict, reader=None):
        self.doc = doc
        self.reader = reader
        self.page = None
        self.text = ""

    def paragraphs(self, page: int) -> str:
        if self.page == page:
            return self.text
        if self.reader is None:
            self.reader = reading.open_reader(self.doc)
        try:
            items = layout(self.reader.pages[page - 1])["items"]
        except Exception as exc:
            raise HTTPException(422, f"第 {page} 页段落排版读取失败，请核对原文。") from exc
        self.text = "\n\n".join(item["original"] for item in items)
        self.page = page
        return self.text


def matches(original: str, body: str, ocr: bool, native: Callable[[], str] | None = None) -> bool:
    if not body.strip():
        return False
    if original == body:
        return True
    if ocr:
        return original == paragraph_text(body)
    left, right = native_words(original), native_words(body)
    if left == right:
        return True
    # A single-column PDF may draw its lines out of order. Only decode the layout when
    # reordering (rather than different characters) could account for this difference.
    if not native or Counter(left.replace(" ", "")) != Counter(right.replace(" ", "")):
        return False
    return original == native()
