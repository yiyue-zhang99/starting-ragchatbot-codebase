import os
import sys
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest

BACKEND_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

from vector_store import VectorStore, SearchResults  # noqa: E402

LIVE = os.getenv("RUN_LIVE") == "1"
live = pytest.mark.skipif(not LIVE, reason="set RUN_LIVE=1 to run live tests")

COURSE = "MCP: Build Rich-Context AI Apps with Anthropic"
COURSE_LINK = "https://example.com/mcp"
LESSON_LINKS = {1: "https://example.com/mcp/l1", 2: "https://example.com/mcp/l2"}


def make_results(docs, metas, error=None):
    return SearchResults(
        documents=list(docs),
        metadata=list(metas),
        distances=[0.1] * len(docs),
        error=error,
    )


@pytest.fixture
def mock_store():
    store = MagicMock(spec=VectorStore)
    store.get_lesson_link.side_effect = lambda title, n: LESSON_LINKS.get(n)
    store.get_course_link.return_value = COURSE_LINK
    store.search.return_value = make_results(
        ["MCP stands for Model Context Protocol.", "Clients talk to servers."],
        [
            {"course_title": COURSE, "lesson_number": 1},
            {"course_title": COURSE, "lesson_number": 2},
        ],
    )
    return store


def text_response(text):
    return SimpleNamespace(
        stop_reason="end_turn",
        content=[SimpleNamespace(type="text", text=text)],
    )


def tool_use_response(name, tool_input, tool_id="toolu_123"):
    return SimpleNamespace(
        stop_reason="tool_use",
        content=[
            SimpleNamespace(
                type="tool_use", name=name, input=tool_input, id=tool_id
            )
        ],
    )
