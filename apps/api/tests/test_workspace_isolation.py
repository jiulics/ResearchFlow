"""Even service-only tests must start inside their own workspace."""

from pathlib import Path

from researchflow import store


def test_service_without_client_uses_empty_temporary_workspace(tmp_path: Path) -> None:
    path = store.database_path()
    assert path.is_relative_to(tmp_path)
    assert not path.exists()
    with store.database() as db:
        assert store.summaries(db) == []
    assert path.is_file()
