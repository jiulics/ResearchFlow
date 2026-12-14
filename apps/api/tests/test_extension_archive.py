"""Only checked-in runtime assets and notices belong in the public extension."""

import json
from pathlib import Path
from zipfile import ZipFile


def test_build_two_identical_extension_archives(monkeypatch, tmp_path):
    root = Path(__file__).resolve().parents[3]
    monkeypatch.syspath_prepend(str(root / "scripts"))
    import package_extension as artifact

    first = artifact.package(tmp_path / "first")
    second = artifact.package(tmp_path / "second")
    assert first.read_bytes() == second.read_bytes()
    with ZipFile(first) as bundle:
        names = set(bundle.namelist())
        files = {file.name for file in (root / "apps/extension").iterdir() if file.is_file()}
        assert names == files | {"LICENSE", "NOTICE"}
        config = json.loads(bundle.read("manifest.json"))
        assert config["action"]["default_popup"] in names
        assert first.name == f"ResearchFlow-extension-{config['version']}.zip"
        assert config["manifest_version"] == 3
        assert b"Apache License" in bundle.read("LICENSE")
        assert b"ResearchFlow" in bundle.read("NOTICE")
