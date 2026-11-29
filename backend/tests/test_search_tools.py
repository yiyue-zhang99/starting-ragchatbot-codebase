from search_tools import CourseSearchTool, ToolManager
from tests.conftest import (
    COURSE,
    COURSE_LINK,
    LESSON_LINKS,
    live,
    make_results,
)


def test_execute_passes_arguments_to_store(mock_store):
    tool = CourseSearchTool(mock_store)
    tool.execute(query="what is mcp", course_name="MCP", lesson_number=1)
    mock_store.search.assert_called_once_with(
        query="what is mcp", course_name="MCP", lesson_number=1
    )


def test_execute_formats_results_with_headers(mock_store):
    out = CourseSearchTool(mock_store).execute(query="mcp")
    assert out == (
        f"[{COURSE} - Lesson 1]\nMCP stands for Model Context Protocol.\n\n"
        f"[{COURSE} - Lesson 2]\nClients talk to servers."
    )


def test_header_without_lesson_number(mock_store):
    mock_store.search.return_value = make_results(
        ["Intro text"], [{"course_title": COURSE, "lesson_number": None}]
    )
    out = CourseSearchTool(mock_store).execute(query="intro")
    assert out == f"[{COURSE}]\nIntro text"


def test_sources_use_lesson_links(mock_store):
    tool = CourseSearchTool(mock_store)
    tool.execute(query="mcp")
    assert tool.last_sources == [
        {"text": f"{COURSE} - Lesson 1", "url": LESSON_LINKS[1]},
        {"text": f"{COURSE} - Lesson 2", "url": LESSON_LINKS[2]},
    ]


def test_sources_fall_back_to_course_link(mock_store):
    mock_store.search.return_value = make_results(
        ["x"], [{"course_title": COURSE, "lesson_number": 9}]
    )
    tool = CourseSearchTool(mock_store)
    tool.execute(query="x")
    assert tool.last_sources == [{"text": f"{COURSE} - Lesson 9", "url": COURSE_LINK}]


def test_sources_deduplicated_and_links_cached(mock_store):
    meta = {"course_title": COURSE, "lesson_number": 1}
    mock_store.search.return_value = make_results(["a", "b", "c"], [meta] * 3)
    tool = CourseSearchTool(mock_store)
    out = tool.execute(query="x")
    assert out.count(f"[{COURSE} - Lesson 1]") == 3
    assert len(tool.last_sources) == 1
    assert mock_store.get_lesson_link.call_count == 1


def test_error_is_returned_verbatim(mock_store):
    mock_store.search.return_value = make_results(
        [], [], error="No course found matching 'Nope'"
    )
    tool = CourseSearchTool(mock_store)
    assert (
        tool.execute(query="x", course_name="Nope") == "No course found matching 'Nope'"
    )
    assert tool.last_sources == []


def test_empty_results_message_includes_filters(mock_store):
    mock_store.search.return_value = make_results([], [])
    out = CourseSearchTool(mock_store).execute(
        query="x", course_name="MCP", lesson_number=3
    )
    assert out == "No relevant content found in course 'MCP' in lesson 3."


def test_tool_manager_registration_and_execution(mock_store):
    tm = ToolManager()
    tool = CourseSearchTool(mock_store)
    tm.register_tool(tool)
    defs = tm.get_tool_definitions()
    assert [d["name"] for d in defs] == ["search_course_content"]
    assert defs[0]["input_schema"]["required"] == ["query"]

    out = tm.execute_tool("search_course_content", query="mcp", course_name="MCP")
    assert "MCP stands for Model Context Protocol." in out
    mock_store.search.assert_called_once_with(
        query="mcp", course_name="MCP", lesson_number=None
    )

    assert len(tm.get_last_sources()) == 2
    tm.reset_sources()
    assert tm.get_last_sources() == []


def test_tool_manager_unknown_tool():
    assert ToolManager().execute_tool("nope") == "Tool 'nope' not found"


@live
def test_live_search_against_real_chroma():
    import os

    from config import config
    from vector_store import VectorStore

    backend = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    store = VectorStore(
        os.path.join(backend, "chroma_db"), config.EMBEDDING_MODEL, config.MAX_RESULTS
    )
    tool = CourseSearchTool(store)
    out = tool.execute(query="what is MCP")
    assert out.startswith("[") and "No relevant content" not in out
    assert tool.last_sources and all(s["url"] for s in tool.last_sources)
