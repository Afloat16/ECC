import json

import pytest
from test_security_regression import observation, run_cli


@pytest.mark.parametrize(("original", "replacement"), [
    ('"claimsCommitCreated": false', '"claimsCommitCreated": true, "claimsCommitCreated": false'),
    ('"observedExit": 0', '"observedExit": 1, "observedExit": 0'),
    ('"subjectRef":', '"subjectRef": "different", "subject\\u0052ef":'),
])
def test_duplicate_members_fail_before_writing_a_packet(tmp_path, original, replacement):
    source = tmp_path / "observation.json"
    output = tmp_path / "packet.json"
    raw = json.dumps(observation())
    assert original in raw
    source.write_text(raw.replace(original, replacement, 1), encoding="utf-8")
    assert run_cli(source, output) == 2
    assert not output.exists()


def test_unique_members_still_compile(tmp_path):
    source = tmp_path / "observation.json"
    output = tmp_path / "packet.json"
    source.write_text(json.dumps(observation()), encoding="utf-8")
    assert run_cli(source, output) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["semanticPageFaults"] == []


@pytest.mark.parametrize("literal", ["1e400", "-1e400", "1.7976931348623159e308"])
def test_overflowing_numbers_fail_before_writing_a_packet(tmp_path, literal):
    source = tmp_path / "observation.json"
    output = tmp_path / "packet.json"
    raw = json.dumps(observation())
    assert '"maximumTestRuntimeSeconds": 600' in raw
    source.write_text(raw.replace('"maximumTestRuntimeSeconds": 600', '"maximumTestRuntimeSeconds": ' + literal), encoding="utf-8")
    assert run_cli(source, output) == 2
    assert not output.exists()


def test_finite_exponents_still_compile(tmp_path):
    source = tmp_path / "observation.json"
    output = tmp_path / "packet.json"
    raw = json.dumps(observation()).replace('"maximumTestRuntimeSeconds": 600', '"maximumTestRuntimeSeconds": 1e100')
    source.write_text(raw, encoding="utf-8")
    assert run_cli(source, output) == 0
    assert json.loads(output.read_text(encoding="utf-8"))["semanticPageFaults"] == []
