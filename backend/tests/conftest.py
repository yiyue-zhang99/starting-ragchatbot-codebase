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


# --- API test infrastructure -------------------------------------------------
#
# app.py can't be imported in tests: at import time it builds a real RAGSystem
# (ChromaDB + embedding model) and mounts StaticFiles on ../frontend. Instead we
# build a test app with the same routes, request/response models and error
# mapping as app.py, backed by a mocked RAGSystem. Keep it in sync with app.py.

SESSION_ID = "session_1"
ANSWER = "MCP is the Model Context Protocol."
SOURCES = [
    {"text": f"{COURSE} - Lesson 1", "url": LESSON_LINKS[1]},
    {"text": f"{COURSE} - Lesson 2", "url": LESSON_LINKS[2]},
]
COURSE_TITLES = [COURSE, "Building Towards Computer Use with Anthropic"]
INDEX_HTML = "<!DOCTYPE html><html><body><h1>Course Materials Assistant</h1></body></html>"


@pytest.fixture
def mock_rag():
    """A RAGSystem stand-in with canned answers for every endpoint."""
    from rag_system import RAGSystem

    rag = MagicMock(spec=RAGSystem)
    rag.session_manager = MagicMock()
    rag.session_manager.create_session.return_value = SESSION_ID
    rag.session_manager.delete_session.return_value = True
    rag.query.return_value = (ANSWER, SOURCES)
    rag.get_course_analytics.return_value = {
        "total_courses": len(COURSE_TITLES),
        "course_titles": COURSE_TITLES,
    }
    return rag


@pytest.fixture
def frontend_dir(tmp_path):
    """A throwaway frontend directory so the static mount has something to serve."""
    (tmp_path / "index.html").write_text(INDEX_HTML)
    return tmp_path


def create_test_app(rag_system, static_dir=None):
    """Mirror of the routes in app.py, wired to the given rag_system."""
    from typing import List, Optional

    import anthropic
    from fastapi import FastAPI, HTTPException
    from fastapi.staticfiles import StaticFiles
    from pydantic import BaseModel

    class QueryRequest(BaseModel):
        query: str
        session_id: Optional[str] = None

    class Source(BaseModel):
        text: str
        url: Optional[str] = None

    class QueryResponse(BaseModel):
        answer: str
        sources: List[Source]
        session_id: str

    class CourseStats(BaseModel):
        total_courses: int
        course_titles: List[str]

    app = FastAPI(title="Course Materials RAG System (test)")

    @app.post("/api/query", response_model=QueryResponse)
    async def query_documents(request: QueryRequest):
        try:
            session_id = request.session_id
            if not session_id:
                session_id = rag_system.session_manager.create_session()
            answer, sources = rag_system.query(request.query, session_id)
            return QueryResponse(answer=answer, sources=sources, session_id=session_id)
        except anthropic.AuthenticationError:
            raise HTTPException(
                status_code=502,
                detail="AI service authentication failed. Check ANTHROPIC_API_KEY.",
            )
        except anthropic.APIError as e:
            raise HTTPException(status_code=502, detail=f"AI service error: {e}")
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/courses", response_model=CourseStats)
    async def get_course_stats():
        try:
            analytics = rag_system.get_course_analytics()
            return CourseStats(
                total_courses=analytics["total_courses"],
                course_titles=analytics["course_titles"],
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.delete("/api/session/{session_id}")
    async def delete_session(session_id: str):
        deleted = rag_system.session_manager.delete_session(session_id)
        return {"session_id": session_id, "deleted": deleted}

    if static_dir is not None:
        app.mount("/", StaticFiles(directory=str(static_dir), html=True), name="static")

    return app


@pytest.fixture
def client(mock_rag, frontend_dir):
    """TestClient for the test app; mock_rag is the RAGSystem behind it."""
    from fastapi.testclient import TestClient

    with TestClient(create_test_app(mock_rag, static_dir=frontend_dir)) as c:
        yield c
