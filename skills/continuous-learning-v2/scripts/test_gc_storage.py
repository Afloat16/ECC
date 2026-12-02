"""Garbage collection must not discard project memories omitted by counters."""

import json
from types import SimpleNamespace

import pytest
from test_parse_instinct import _make_project, _mod

pytest_plugins = ["test_parse_instinct"]


@pytest.mark.parametrize("relative", [
    "instincts/pending/review.yaml",
    "observations.archive/older.jsonl",
    "evolved/skills/learned/SKILL.md",
    "instincts/personal/unparseable.yaml",
    "future-format/saved.bin",
])
def test_gc_preserves_project_with_unindexed_files(patch_globals, relative):
    tree = patch_globals
    _make_project(tree, pid="saved")
    root = tree["projects_dir"] / "saved"
    saved = root / relative
    saved.parent.mkdir(parents=True, exist_ok=True)
    saved.write_bytes(b"preserve these bytes\n")
    tree["registry_file"].write_text(json.dumps({"saved": {"name": "saved"}}))
    assert _mod._project_counts("saved")["total"] == 0

    assert _mod._cmd_projects_gc(SimpleNamespace(dry_run=False, force=True)) == 0

    assert saved.read_bytes() == b"preserve these bytes\n"
    assert "saved" in json.loads(tree["registry_file"].read_text())


def test_gc_still_removes_only_empty_directory_scaffolding(patch_globals):
    tree = patch_globals
    _make_project(tree, pid="empty")
    tree["registry_file"].write_text(json.dumps({"empty": {"name": "empty"}}))
    assert _mod._cmd_projects_gc(SimpleNamespace(dry_run=False, force=True)) == 0
    assert not (tree["projects_dir"] / "empty").exists()
    assert json.loads(tree["registry_file"].read_text()) == {}


def test_gc_does_not_follow_or_delete_project_symlinks(patch_globals, tmp_path):
    tree = patch_globals
    external = tmp_path / "external"
    external.mkdir()
    target = tree["projects_dir"] / "saved"
    target.symlink_to(external, target_is_directory=True)
    tree["registry_file"].write_text(json.dumps({"saved": {"name": "saved"}}))
    assert _mod._cmd_projects_gc(SimpleNamespace(dry_run=False, force=True)) == 0
    assert target.is_symlink()
    assert external.is_dir()


def test_gc_preserves_project_when_storage_cannot_be_scanned(patch_globals, monkeypatch):
    tree = patch_globals
    _make_project(tree, pid="saved")
    tree["registry_file"].write_text(json.dumps({"saved": {"name": "saved"}}))

    def unreadable_walk(path, onerror):
        onerror(PermissionError("denied"))
        return iter(())

    monkeypatch.setattr(_mod.os, "walk", unreadable_walk)
    assert _mod._cmd_projects_gc(SimpleNamespace(dry_run=False, force=True)) == 0
    assert (tree["projects_dir"] / "saved").exists()
    assert "saved" in json.loads(tree["registry_file"].read_text())


def test_gc_clears_registry_entries_without_storage(patch_globals):
    tree = patch_globals
    tree["registry_file"].write_text(json.dumps({"gone": {"name": "gone"}}))
    assert _mod._cmd_projects_gc(SimpleNamespace(dry_run=False, force=True)) == 0
    assert json.loads(tree["registry_file"].read_text()) == {}


def test_gc_keeps_nested_directory_symlinks(patch_globals, tmp_path):
    tree = patch_globals
    _make_project(tree, pid="saved")
    external = tmp_path / "external"
    external.mkdir()
    link = tree["projects_dir"] / "saved" / "linked-data"
    link.symlink_to(external, target_is_directory=True)
    tree["registry_file"].write_text(json.dumps({"saved": {"name": "saved"}}))
    assert _mod._cmd_projects_gc(SimpleNamespace(dry_run=False, force=True)) == 0
    assert link.is_symlink()
    assert external.is_dir()
