"""Keep tag identity across upgrade, backup import and an older document restore."""

import sqlite3
from contextlib import closing

import pytest

from researchflow.migrations import CURRENT
from researchflow.store import database as workspace

from .test_backup_import import PREVIEW, RESTORE, confirmation, export, upload
from .test_backup_inspection import change
from .test_tag_history import FIRST, merge, restore, seed_note

LEGACY = "DROP TABLE tag_redirects; PRAGMA user_version=7;"


def test_old_library_gets_empty_redirects_without_changing_documents(client, database):
    seed_note(client)
    initial = client.get(FIRST).json()
    with closing(sqlite3.connect(database)) as db:
        db.executescript(LEGACY)
    assert client.get(FIRST).json() == initial
    with workspace() as db:
        assert db.execute("PRAGMA user_version").fetchone()[0] == CURRENT
        assert db.execute("SELECT count(*) FROM tag_redirects").fetchone()[0] == 0
    merge(client)
    assert restore(client, 2)["tags"] == [2]


def test_import_old_or_merged_library(client, tmp_path):
    seed_note(client)
    old = change(tmp_path / "older.db", export(client), LEGACY)
    merge(client)
    latest = export(client)
    for content, version in ((old, 7), (latest, CURRENT)):
        files = upload(content)
        review = client.post(PREVIEW, files=files)
        assert review.is_success and review.json()["version"] == version, review.text
        result = client.post(RESTORE, files=files, data=confirmation(review.json()))
        assert result.is_success, result.text
        if version == 7:
            assert client.get("/api/documents/1").json()["tags"] == [1, 2]
        else:
            assert restore(client, 2)["tags"] == [2]


@pytest.mark.parametrize(
    "sql",
    [
        "INSERT INTO tag_redirects VALUES (3,2)",
        "UPDATE sqlite_sequence SET seq=0 WHERE name='tags'",
        "DELETE FROM sqlite_sequence WHERE name='tags'",
        "DROP TABLE tag_redirects",
    ],
)
def test_import_rejects_recycled_tag_ids_or_missing_table(client, tmp_path, sql):
    seed_note(client)
    merge(client)
    broken = change(tmp_path / "broken.db", export(client), sql)
    assert client.post(PREVIEW, files=upload(broken)).status_code == 422
    assert client.get("/api/documents/1").json()["tags"] == [2]
