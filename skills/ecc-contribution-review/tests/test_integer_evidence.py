import pytest
from test_compile_contribution_review import compile_data, worked


@pytest.mark.parametrize("field", ["expectedExit", "observedExit"])
@pytest.mark.parametrize("value", [False, 0.0])
def test_gate_exit_codes_must_be_integers(field, value):
    data = worked()
    data["validationMatrix"][0][field] = value
    packet = compile_data(data)
    assert "validation_matrix_failed" in packet["controllerDecision"]["reasonCodes"]


@pytest.mark.parametrize("field", ["documentedAgents", "documentedSkills", "documentedCommands"])
def test_documented_catalog_counts_must_be_integers(field):
    data = worked()
    data["catalogContract"][field] = float(data["catalogContract"][field])
    packet = compile_data(data)
    assert "catalog_reconciliation_failed" in packet["controllerDecision"]["reasonCodes"]


def test_true_cannot_stand_in_for_one_documented_agent():
    data = worked()
    data["catalogContract"]["filesystemAgents"] = 1
    data["catalogContract"]["documentedAgents"] = True
    packet = compile_data(data)
    assert "catalog_reconciliation_failed" in packet["controllerDecision"]["reasonCodes"]


@pytest.mark.parametrize(("section", "field", "code"), [
    ("commitContract", "subjectLength", "commit_contract_failed"),
    ("checkpointContract", "plannedRunnerCount", "checkpoint_contract_failed"),
])
def test_declared_lengths_and_runner_counts_must_be_integers(section, field, code):
    data = worked()
    data[section][field] = float(data[section][field])
    assert code in compile_data(data)["controllerDecision"]["reasonCodes"]
