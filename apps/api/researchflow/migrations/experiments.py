SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    filename TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    dataset TEXT,
    seed INTEGER,
    evaluation TEXT,
    created_at TEXT NOT NULL,
    row_count INTEGER NOT NULL,
    metrics TEXT NOT NULL,
    raw_header TEXT NOT NULL,
    content BLOB NOT NULL
);
CREATE TABLE IF NOT EXISTS observations (
    run_id INTEGER NOT NULL REFERENCES runs(id) ON DELETE CASCADE,
    epoch INTEGER NOT NULL,
    line INTEGER NOT NULL,
    raw_row TEXT NOT NULL,
    readings TEXT NOT NULL,
    PRIMARY KEY (run_id, epoch)
) WITHOUT ROWID;
"""
