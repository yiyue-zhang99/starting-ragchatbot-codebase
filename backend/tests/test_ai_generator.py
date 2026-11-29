from unittest.mock import MagicMock, patch

import pytest

from ai_generator import AIGenerator
from tests.conftest import text_response, tool_use_response

TOOLS = [{"name": "search_course_content", "input_schema": {"type": "object"}}]


@pytest.fixture
def gen():
    with patch("ai_generator.anthropic.Anthropic") as Client:
        g = AIGenerator(api_key="test", model="test-model")
        g.client = Client.return_value
        yield g


def test_direct_answer_no_tool(gen):
    gen.client.messages.create.return_value = text_response("4")
    tm = MagicMock()
    assert gen.generate_response("2+2?", tools=TOOLS, tool_manager=tm) == "4"
    tm.execute_tool.assert_not_called()
    assert gen.client.messages.create.call_count == 1


def test_first_call_includes_tools_and_history(gen):
    gen.client.messages.create.return_value = text_response("ok")
    gen.generate_response(
        "q", conversation_history="User: hi", tools=TOOLS, tool_manager=MagicMock()
    )
    kwargs = gen.client.messages.create.call_args.kwargs
    assert kwargs["tools"] == TOOLS
    assert kwargs["tool_choice"] == {"type": "auto"}
    assert kwargs["system"].endswith("Previous conversation:\nUser: hi")
    assert kwargs["messages"] == [{"role": "user", "content": "q"}]


def _run_tool_flow(gen):
    tool_input = {"query": "what is MCP", "course_name": "MCP"}
    first = tool_use_response("search_course_content", tool_input, "toolu_abc")
    gen.client.messages.create.side_effect = [
        first,
        text_response("MCP is a protocol."),
    ]
    tm = MagicMock()
    tm.execute_tool.return_value = "[MCP - Lesson 1]\ncontent"
    answer = gen.generate_response("what is MCP?", tools=TOOLS, tool_manager=tm)
    return answer, tm, first


def test_tool_use_calls_search_tool_with_model_inputs(gen):
    answer, tm, _ = _run_tool_flow(gen)
    tm.execute_tool.assert_called_once_with(
        "search_course_content", query="what is MCP", course_name="MCP"
    )
    assert answer == "MCP is a protocol."
    assert gen.client.messages.create.call_count == 2


def test_followup_messages_contain_tool_result(gen):
    _, _, first = _run_tool_flow(gen)
    msgs = gen.client.messages.create.call_args_list[1].kwargs["messages"]
    assert msgs[0] == {"role": "user", "content": "what is MCP?"}
    assert msgs[1] == {"role": "assistant", "content": first.content}
    assert msgs[2] == {
        "role": "user",
        "content": [
            {
                "type": "tool_result",
                "tool_use_id": "toolu_abc",
                "content": "[MCP - Lesson 1]\ncontent",
            }
        ],
    }


def test_followup_call_defines_tools(gen):
    """The API rejects tool_use/tool_result blocks in a request with no `tools`."""
    _run_tool_flow(gen)
    followup = gen.client.messages.create.call_args_list[1].kwargs
    assert followup.get("tools") == TOOLS


def test_api_error_propagates(gen):
    gen.client.messages.create.side_effect = RuntimeError("boom")
    with pytest.raises(RuntimeError):
        gen.generate_response("q", tools=TOOLS, tool_manager=MagicMock())
