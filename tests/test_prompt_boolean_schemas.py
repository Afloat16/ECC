"""Valid boolean JSON Schemas must remain usable in textual tool prompts."""

from copy import deepcopy

import pytest

from llm.core.types import Message, Role, ToolDefinition
from llm.prompt import adapt_messages_for_provider


@pytest.mark.parametrize("allowed,expected_type", [(True, "any"), (False, "never")])
@pytest.mark.parametrize("required", [True, False])
def test_boolean_property_schemas_render_without_mutating_tools(allowed, expected_type, required):
    parameters = {"type": "object", "properties": {"payload": allowed}}
    if required:
        parameters["required"] = ["payload"]
    original = deepcopy(parameters)
    tool = ToolDefinition(name="record", description="Record data", parameters=parameters)
    result = adapt_messages_for_provider([Message(role=Role.USER, content="record data")], "ollama", [tool])
    assert f"payload: {expected_type}" in result[0].content
    assert ("(required)" if required else "(optional)") in result[0].content
    assert parameters == original


def test_mixed_object_and_boolean_property_schemas_keep_descriptions():
    tool = ToolDefinition(name="record", description="Record data", parameters={
        "type": "object",
        "properties": {
            "label": {"type": "string", "description": "A readable label"},
            "payload": True,
            "disabled": False,
        },
    })
    result = adapt_messages_for_provider([Message(role=Role.USER, content="record data")], "ollama", [tool])
    assert "label: string (optional) - A readable label" in result[0].content
    assert "payload: any" in result[0].content
    assert "disabled: never" in result[0].content


@pytest.mark.parametrize("invalid", [None, [], "string", 1])
def test_invalid_property_schema_has_a_clear_type_error(invalid):
    tool = ToolDefinition(name="record", description="Record data", parameters={
        "type": "object", "properties": {"payload": invalid},
    })
    with pytest.raises(TypeError, match="payload.*schema object or boolean"):
        adapt_messages_for_provider([Message(role=Role.USER, content="record data")], "ollama", [tool])
