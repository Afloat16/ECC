"""Malformed pack metadata should produce an actionable inspection report."""

import json
import shutil

import pytest
from test_pack import FIXTURE, pack_mod


@pytest.mark.parametrize("filename", ["pack.json", "grade.json", "cadence.json", "spec.json"])
@pytest.mark.parametrize("payload", [b'{"truncated":', b'\xff', b'[]', b'null', b'"text"'])
def test_invalid_metadata_is_reported_without_crashing(tmp_path, filename, payload):
    directory = tmp_path / "style"
    shutil.copytree(FIXTURE, directory)
    (directory / filename).write_bytes(payload)
    report = pack_mod.load(directory).inspect()
    assert report["validation"]["status"] == "invalid"
    assert any(filename in error for error in report["validation"]["errors"])
    assert (directory / filename).read_bytes() == payload


def test_invalid_artifact_inventory_does_not_crash_lut_inspection(tmp_path):
    directory = tmp_path / "style"
    shutil.copytree(FIXTURE, directory)
    path = directory / "pack.json"
    manifest = json.loads(path.read_text(encoding="utf-8"))
    manifest["artifacts"] = ["invalid"]
    path.write_text(json.dumps(manifest), encoding="utf-8")
    (directory / "look.cube").write_text("placeholder", encoding="utf-8")
    report = pack_mod.load(directory).inspect()
    assert report["validation"]["status"] == "invalid"
    assert any("artifacts" in error for error in report["validation"]["errors"])
