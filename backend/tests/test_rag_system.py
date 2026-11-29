from unittest.mock import patch

import anthropic
import httpx
import pytest

from config import Config
from tests.conftest import COURSE, LESSON_LINKS, live, text_response, tool_use_response


@pytest.fixture
def rag(mock_store):
    with (
        patch("rag_system.VectorStore", return_value=mock_store),
        patch("ai_generator.anthropic.Anthropic") as Client,
    ):
        from rag_system import RAGSystem

        system = RAGSystem(Config(ANTHROPIC_API_KEY="test"))
        system.ai_generator.client = Client.return_value
        yield system


def create(rag):
    return rag.ai_generator.client.messages.create


def test_content_query_runs_search_and_returns_sources(rag, mock_store):
    create(rag).side_effect = [
        tool_use_response("search_course_content", {"query": "what is MCP"}),
        text_response("MCP is the Model Context Protocol."),
    ]
    answer, sources = rag.query("What is MCP?")

    assert answer == "MCP is the Model Context Protocol."
    mock_store.search.assert_called_once_with(
        query="what is MCP", course_name=None, lesson_number=None
    )
    assert sources == [
        {"text": f"{COURSE} - Lesson 1", "url": LESSON_LINKS[1]},
        {"text": f"{COURSE} - Lesson 2", "url": LESSON_LINKS[2]},
    ]
    assert rag.search_tool.last_sources == []  # reset after query

    first = create(rag).call_args_list[0].kwargs
    assert "What is MCP?" in first["messages"][0]["content"]
    assert first["tools"][0]["name"] == "search_course_content"


def test_tool_result_reaches_model(rag):
    create(rag).side_effect = [
        tool_use_response("search_course_content", {"query": "mcp"}, "toolu_1"),
        text_response("ok"),
    ]
    rag.query("q")
    tool_result = create(rag).call_args_list[1].kwargs["messages"][2]["content"][0]
    assert tool_result["tool_use_id"] == "toolu_1"
    assert "MCP stands for Model Context Protocol." in tool_result["content"]


def test_general_query_has_no_sources(rag, mock_store):
    create(rag).return_value = text_response("4")
    answer, sources = rag.query("What is 2+2?")
    assert (answer, sources) == ("4", [])
    mock_store.search.assert_not_called()


def test_session_history_is_used(rag):
    create(rag).return_value = text_response("first answer")
    sid = rag.session_manager.create_session()
    rag.query("first question", sid)
    rag.query("second question", sid)
    system = create(rag).call_args_list[1].kwargs["system"]
    assert "User: first question" in system and "Assistant: first answer" in system


def test_auth_error_propagates(rag):
    """This is what the API endpoint turns into a 500, shown in the UI as 'Query failed'."""
    req = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    create(rag).side_effect = anthropic.AuthenticationError(
        "invalid x-api-key", response=httpx.Response(401, request=req), body=None
    )
    with pytest.raises(anthropic.AuthenticationError):
        rag.query("What is MCP?")


@live
def test_live_content_query():
    import os

    from config import config
    from rag_system import RAGSystem

    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg = Config(
        ANTHROPIC_API_KEY=config.ANTHROPIC_API_KEY,
        CHROMA_PATH=os.path.join(backend, "chroma_db"),
    )
    answer, sources = RAGSystem(cfg).query(
        "What is covered in lesson 1 of the MCP course?"
    )
    assert answer.strip()
    assert sources
