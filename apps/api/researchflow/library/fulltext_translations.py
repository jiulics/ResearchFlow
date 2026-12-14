"""Read the latest draft per page using the reader's source and revision rules."""

from collections.abc import Iterator
from sqlite3 import Connection

from ..services.translation_revisions import NEWEST, source_changed
from ..services.translation_sources import NativePages
from .fulltext_scope import PDF

# Rank only IDs and dates. Fetch the winning text before checking for staleness,
# so an older, matching draft cannot reappear after the latest draft becomes stale.
LATEST = f"""
SELECT t.page,t.original,t.translated,p.body,p.ocr
FROM translations AS t
LEFT JOIN paper_text AS p ON p.sha=t.sha AND p.page=t.page
WHERE t.sha=:sha AND t.page BETWEEN 1 AND :pages AND t.language=:language
  AND t.rowid IN (
      SELECT winner FROM (
          SELECT rowid AS winner, row_number() OVER (
              PARTITION BY page{NEWEST}
          ) AS position
          FROM translations
          WHERE sha=:sha AND page BETWEEN 1 AND :pages AND language=:language
      ) WHERE position=1
  )
ORDER BY t.page
"""


def translated_pages(
    db: Connection, doc: PDF, language: str
) -> Iterator[tuple[int, bool, str | None]]:
    """Yield saved pages, using None for drafts whose source has changed."""
    layouts = NativePages({"paper_id": doc.paper_id, "id": doc.version_id})
    params = {"sha": doc.sha, "pages": doc.pages, "language": language}
    for row in db.execute(LATEST, params):
        text = row["translated"]
        if not text or text.isspace():
            continue
        source = row if row["body"] is not None else None
        stale = source_changed(row, source, layouts)
        yield row["page"], bool(row["ocr"]), None if stale else text
