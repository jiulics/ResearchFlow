"""Explicit public PDF links are independent of source pages and uploaded PDF versions."""

CAPTURE_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS paper_pdf_links (
        paper_id INTEGER NOT NULL REFERENCES papers(id) ON DELETE CASCADE,
        url TEXT NOT NULL,
        PRIMARY KEY (paper_id,url)) WITHOUT ROWID""",
]
