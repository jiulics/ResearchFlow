"""Visit requested PDF pages without resubmitting already corrected text to a model."""

from functools import partial
from io import BytesIO

from fastapi import HTTPException
from pypdf import PdfReader

from .database import workspace
from .page_edits import cached_text, check_pdf
from .paragraphs import originals
from .reading import page_text, source
from .translation_revisions import NEWEST, RECENT, source_changed
from .translation_sources import NativePages


def is_saved(db, doc, page, language, layouts):
    """Only content and target language matter for gap filling, not model settings."""
    check_pdf(db, doc, page)
    row = db.execute(
        RECENT + " AND page=?" + NEWEST + " LIMIT 1", (doc["sha256"], language, page)
    ).fetchone()
    return row is not None and not source_changed(row, cached_text(db, doc, page), layouts)


def visit(doc, number, pdf, layouts, data, process):
    if data.fill_missing:
        with workspace() as db:
            if is_saved(db, doc, number, data.language, layouts):
                return "preserved"
    text = originals(doc, number, pdf) if data.paragraphs else page_text(doc, number, pdf)["body"]
    if not text:
        return "empty"
    return process(number, text, layouts)


def run(job, doc, data, cfg, translate_page):
    pages = range(1, doc["page_count"] + 1) if data.all_pages else [data.page]
    pdf = PdfReader(BytesIO(source(doc)))
    layouts = NativePages(doc, pdf)
    process = partial(translate_page, doc, data, cfg, job.checkpoint)
    empty, rejected, preserved = [], [], 0
    for number in pages:
        job.checkpoint()
        job.message = f"第 {number} 页"
        try:
            status = visit(doc, number, pdf, layouts, data, process)
        except HTTPException as exc:
            # A page layout or missing literal can be fixed independently. Conflicts,
            # transport failures and cancellation must still pause or stop the task.
            if not data.fill_missing or exc.status_code != 422:
                raise
            rejected.append({"page": number, "reason": exc.detail})
        else:
            if status == "empty":
                empty.append(number)
            elif status == "preserved":
                preserved += 1
        job.current += 1
    if data.fill_missing:
        return {"empty": empty, "preserved": preserved, "rejected": rejected}
    return {"empty": empty}
