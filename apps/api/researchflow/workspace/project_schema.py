"""Version-specific reading positions and user-selected project resources."""

PROJECT_SCHEMA = [
    """CREATE TABLE IF NOT EXISTS reading_positions (
        version_id INTEGER PRIMARY KEY REFERENCES paper_versions(id) ON DELETE CASCADE,
        page INTEGER NOT NULL CHECK(page >= 1),
        updated_at TEXT NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS project_jobs (
        project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
        job_id TEXT REFERENCES training_jobs(id) ON DELETE CASCADE,
        linked_at TEXT NOT NULL,
        PRIMARY KEY (project_id, job_id)) WITHOUT ROWID""",
    """CREATE TABLE IF NOT EXISTS project_plots (
        project_id INTEGER REFERENCES projects(id) ON DELETE CASCADE,
        plot_id INTEGER REFERENCES saved_plots(id) ON DELETE CASCADE,
        linked_at TEXT NOT NULL,
        PRIMARY KEY (project_id, plot_id)) WITHOUT ROWID""",
]
