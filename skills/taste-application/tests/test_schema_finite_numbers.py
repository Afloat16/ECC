"""Non-finite measurements must not pass pack metadata validation."""

import json
import shutil

import pytest
from test_pack import FIXTURE, pack_mod

schema = pack_mod.schema


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
@pytest.mark.parametrize("spec", [{"type": "number"}, {"type": ["number", "null"]}, {}])
def test_nonfinite_values_are_not_valid_json_numbers(value, spec):
    errors = schema.validate(value, spec)
    assert errors
    assert "finite" in errors[0]


@pytest.mark.parametrize("filename,key", [("grade.json", "contrast"), ("cadence.json", "mean_shot")])
@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_pack_inspection_rejects_nonfinite_measurements(tmp_path, filename, key, value):
    directory = tmp_path / "pack"
    shutil.copytree(FIXTURE, directory)
    path = directory / filename
    data = json.loads(path.read_text(encoding="utf-8"))
    data[key] = value
    path.write_text(json.dumps(data), encoding="utf-8")
    report = pack_mod.load(directory).inspect()
    assert report["validation"]["status"] == "invalid"
    assert any(key in error and "finite" in error for error in report["validation"]["errors"])


@pytest.mark.parametrize("value", [0, -3, 0.25, 1e300, 10**400])
def test_finite_numbers_and_arbitrary_precision_integers_remain_valid(value):
    assert schema.validate(value, {"type": "number"}) == []
