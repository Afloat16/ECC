"""Observation merges preserve source data and complete JSONL records."""

import json
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_parse_instinct import _make_project, _mod

pytest_plugins = ["test_parse_instinct"]


def seed_merge(tree):
    _make_project(tree, pid="src")
    _make_project(tree, pid="dest")
    tree["registry_file"].write_text(json.dumps({"src": {}, "dest": {}}))
    return tree["projects_dir"] / "src", tree["projects_dir"] / "dest"


def merge():
    return _mod._cmd_projects_merge(SimpleNamespace(from_id="src", into_id="dest", dry_run=False, force=True))


@pytest.mark.parametrize("error", [PermissionError("unreadable"), UnicodeDecodeError("utf8", b"\xff", 0, 1, "invalid")])
def test_source_read_failure_keeps_project_and_registry(patch_globals, monkeypatch, error):
    tree = patch_globals
    source, destination = seed_merge(tree)
    observations = source / "observations.jsonl"
    observations.write_text('{"source": true}\n', encoding="utf-8")
    original_read = Path.read_text

    def read(path, *args, **kwargs):
        if path == observations:
            raise error
        return original_read(path, *args, **kwargs)

    monkeypatch.setattr(Path, "read_text", read)
    assert merge() == 1
    assert observations.read_bytes() == b'{"source": true}\n'
    assert "src" in json.loads(tree["registry_file"].read_text())
    assert not (destination / "observations.jsonl").exists()


@pytest.mark.parametrize("ending", ["", "\n", "\r\n"])
def test_merge_preserves_destination_record_boundaries(patch_globals, ending):
    source, destination = seed_merge(patch_globals)
    first = {"destination": "保留"}
    second = {"source": "new"}
    (destination / "observations.jsonl").write_text(json.dumps(first) + ending, encoding="utf-8")
    (source / "observations.jsonl").write_text(json.dumps(second) + "\n", encoding="utf-8")
    assert merge() == 0
    actual = (destination / "observations.jsonl").read_text(encoding="utf-8")
    assert [json.loads(line) for line in actual.splitlines()] == [first, second]
    assert not source.exists()


def test_unicode_line_separator_inside_json_string_remains_one_record(patch_globals):
    source, destination = seed_merge(patch_globals)
    record = {"text": "before\u2028after"}
    (source / "observations.jsonl").write_text(json.dumps(record, ensure_ascii=False) + "\n", encoding="utf-8")
    assert merge() == 0
    actual = (destination / "observations.jsonl").read_text(encoding="utf-8")
    assert [json.loads(line) for line in actual.split("\n") if line] == [record]


def test_empty_observation_file_does_not_create_destination_file(patch_globals):
    source, destination = seed_merge(patch_globals)
    (source / "observations.jsonl").write_text("  \n\n", encoding="utf-8")
    assert merge() == 0
    assert not (destination / "observations.jsonl").exists()


def test_invalid_utf8_source_is_reported_without_removing_it(patch_globals):
    source, destination = seed_merge(patch_globals)
    observations = source / "observations.jsonl"
    observations.write_bytes(b"\xff\n")
    assert merge() == 1
    assert observations.read_bytes() == b"\xff\n"
    assert "src" in json.loads(patch_globals["registry_file"].read_text())


def test_destination_open_failure_keeps_source(patch_globals, monkeypatch):
    source, destination = seed_merge(patch_globals)
    observations = source / "observations.jsonl"
    observations.write_text('{"source": true}\n', encoding="utf-8")
    original_open = open

    def failed_append(path, mode="r", *args, **kwargs):
        if Path(path) == destination / "observations.jsonl" and "a" in mode:
            raise PermissionError("destination is read-only")
        return original_open(path, mode, *args, **kwargs)

    monkeypatch.setattr("builtins.open", failed_append)
    assert merge() == 1
    assert observations.exists()
    assert "src" in json.loads(patch_globals["registry_file"].read_text())
