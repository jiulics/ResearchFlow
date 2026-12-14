"""Offline fixtures for the Windows notices builder. No compiler or installer needed."""

import hashlib
import json
import shutil
from pathlib import Path
from zipfile import ZipFile

import pytest


@pytest.fixture()
def notices(monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[3] / "scripts"))
    import notices

    return notices


def test_cargo_graph_excludes_build_and_dev_only_packages(notices):
    def node(name, *dependencies):
        deps = [{"pkg": pkg, "dep_kinds": [{"kind": kind}]} for pkg, kind in dependencies]
        return {"id": name, "deps": deps}

    nodes = [
        node("main", ("tests", "dev"), ("builder", "build"), ("runtime", None)),
        node("runtime", ("shared", None)),
        node("shared", ("runtime", None)),
        node("tests"),
        node("builder"),
    ]
    metadata = {"packages": nodes, "resolve": {"root": "main", "nodes": nodes}}
    assert [p["id"] for p in notices.catalog.normal_packages(metadata)] == ["runtime", "shared"]


def test_npm_reads_nested_production_packages_only(notices, tmp_path):
    name = "node_modules/common/node_modules/leaf"
    package = tmp_path / name
    package.mkdir(parents=True)
    (package / "LICENCE-MIT").write_bytes(b"Original")
    manifest = {"name": "leaf", "version": "1", "license": "MIT"}
    (package / "package.json").write_text(json.dumps(manifest), "utf-8")
    lock = {"": {}, "node_modules/vite": {"dev": True}, name: {"version": "1"}}
    (tmp_path / "package-lock.json").write_text(json.dumps({"packages": lock}), "utf-8")
    (component,) = notices.catalog.npm(tmp_path)
    assert component.name == "leaf" and component.files == [package / "LICENCE-MIT"]
    manifest["version"] = "2"
    (package / "package.json").write_text(json.dumps(manifest), "utf-8")
    with pytest.raises(ValueError, match="locked"):
        list(notices.catalog.npm(tmp_path))


def test_python_sources_require_frozen_sidecar(notices, tmp_path):
    analysis = tmp_path / "Analysis-00.toc"
    analysis.write_text(repr((["scripts"], [("module", "app.py", "PYMODULE")])), "utf-8")
    with pytest.raises(ValueError, match="sidecar"):
        notices.python_packages.frozen_files(analysis)
    analysis.write_text(repr(([("script", "sidecar.py", "PYSOURCE")],)), "utf-8")
    assert notices.python_packages.frozen_files(analysis) == {Path("sidecar.py")}


def test_upstream_supplement_only_applies_to_reviewed_versions(notices):
    for key in notices.supplements.SUPPLEMENTS:
        package = notices.catalog.Component(*key, [])
        (text,) = notices.supplements.supplement(package).files
        assert text.is_file() and text.stat().st_size > 0
    unknown = notices.catalog.Component("npm", "tr46", "99", "MIT", [])
    assert not notices.supplements.supplement(unknown).files


@pytest.fixture()
def language(notices, tmp_path, monkeypatch):
    source, runtime = tmp_path / "source", tmp_path / "runtime"
    name = "@tesseract.js-data/eng"
    package = "node_modules/" + name
    folder = source / package
    asset = runtime / "vendor" / "ocr" / "eng.traineddata.gz"
    asset.parent.mkdir(parents=True)
    asset.write_bytes(b"example")
    digest = hashlib.sha256(asset.read_bytes()).hexdigest()
    monkeypatch.setattr(notices.ocr, "TRAINED_DATA", {"eng": digest})
    binary = folder / notices.ocr.VARIANT / asset.name
    binary.parent.mkdir(parents=True)
    binary.write_bytes(asset.read_bytes())
    meta = {"name": name, "version": "1.0.0", "license": "MIT"}
    lock = {
        "": {"devDependencies": {name: "1.0.0"}},
        package: dict(meta, dev=True, integrity="sha512-fake"),
    }
    (source / "package-lock.json").write_text(json.dumps({"packages": lock}), "utf-8")
    (folder / "package.json").write_text(json.dumps(meta), "utf-8")
    return source, runtime, asset, folder


def test_ocr_license_follows_the_actual_data(notices, language, tmp_path):
    source, runtime, asset, _ = language
    assert not list(notices.catalog.npm(source))
    (component,) = notices.ocr.ocr_assets(source, runtime)
    assert component.license == "Apache-2.0" and component.name == asset.name
    entries = notices.bundle.index_entries([component], tmp_path)
    details = entries[0]["asset"]
    assert details["sha256"] == hashlib.sha256(asset.read_bytes()).hexdigest()
    assert details["build_source"]["declared_license"] == "MIT"
    assert details["build_source"]["license_text_in_package"] is False
    notices.ocr.verify_ocr_assets(runtime, entries)
    entries[0]["texts"] = []
    with pytest.raises(ValueError, match="notice"):
        notices.ocr.verify_ocr_assets(runtime, entries)
    asset.write_bytes(b"changed data")
    with pytest.raises(ValueError, match="Review"):
        list(notices.ocr.ocr_assets(source, runtime))


@pytest.mark.parametrize("change", ["extra", "wrapper", "metadata", "license", "source"])
def test_ocr_source_and_asset_drift_requires_review(notices, language, monkeypatch, change):
    source, runtime, asset, folder = language
    if change == "extra":
        asset.with_name("third.traineddata.gz").write_bytes(b"extra")
    if change == "wrapper":
        asset.with_name("index.js").write_text("module.exports={}", "utf-8")
    if change == "metadata":
        (folder / "LICENSE").write_bytes(b"new license")
    if change == "license":
        monkeypatch.setattr(notices.ocr, "LICENSE_SHA256", "missing")
    if change == "source":
        (folder / notices.ocr.VARIANT / asset.name).write_bytes(b"changed")
    with pytest.raises(ValueError, match="Review"):
        list(notices.ocr.ocr_assets(source, runtime))


def test_notices_retain_originals_deduplicate_and_verify_release(notices, tmp_path):
    for name in notices.bundle.PROJECT_FILES:
        (tmp_path / name).write_text(name, "utf-8")
    text = tmp_path / "COPYING"
    text.write_bytes(b"Sample text\r\n")
    component = notices.catalog.Component
    components = [
        component("cargo", "one", "1", "MIT", [text]),
        component("npm", "two", "2", "MIT", [text]),
        component("python", "three", "3", "BSD", []),
    ]
    output = tmp_path / "output"
    notices.write_bundle(tmp_path, output, "1.2.3", components)
    (stored,) = list((output / "texts").iterdir())
    assert stored.read_bytes() == text.read_bytes()
    assert stored.stem == hashlib.sha256(text.read_bytes()).hexdigest()
    missing = (output / "MISSING.tsv").read_text("utf-8-sig").splitlines()
    assert len(missing) == 2 and missing[1].split("\t")[1] == "three"
    manifest = json.loads((output / "manifest.json").read_text("utf-8"))
    assert manifest["release"] == "1.2.3" and len(manifest["components"]) == 3
    archives = (tmp_path / "a.zip", tmp_path / "b.zip")
    for target in archives:
        notices.archive(output, target)
    assert archives[0].read_bytes() == archives[1].read_bytes()
    with ZipFile(archives[0]) as archive:
        assert archive.testzip() is None
        assert archive.read("ResearchFlow-notices/NOTICE") == b"NOTICE"
        assert all(str(tmp_path).encode() not in archive.read(name) for name in archive.namelist())
    release = tmp_path / "release"
    copied = shutil.copytree(output, release / "_internal" / notices.FOLDER)
    notices.verify_copy(output, release)
    (copied / "NOTICE").write_bytes(b"outdated")
    with pytest.raises(RuntimeError, match="outdated"):
        notices.verify_copy(output, release)


def test_local_paths_do_not_ship(notices, tmp_path):
    (tmp_path / "LICENSE").write_text(json.dumps(str(tmp_path)), "utf-8")
    with pytest.raises(ValueError, match="Local build path"):
        notices.bundle.check_private_paths(tmp_path, tmp_path)
