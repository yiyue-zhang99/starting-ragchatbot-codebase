import anthropic
import httpx
import pytest

from tests.conftest import ANSWER, COURSE_TITLES, INDEX_HTML, SESSION_ID, SOURCES

pytestmark = pytest.mark.api


def _api_error(cls, status):
    request = httpx.Request("POST", "https://api.anthropic.com/v1/messages")
    response = httpx.Response(status, request=request)
    return cls("boom", response=response, body=None)


# --- POST /api/query ---------------------------------------------------------

def test_query_without_session_creates_one(client, mock_rag):
    resp = client.post("/api/query", json={"query": "What is MCP?"})

    assert resp.status_code == 200
    assert resp.json() == {"answer": ANSWER, "sources": SOURCES, "session_id": SESSION_ID}
    mock_rag.session_manager.create_session.assert_called_once_with()
    mock_rag.query.assert_called_once_with("What is MCP?", SESSION_ID)


def test_query_with_session_reuses_it(client, mock_rag):
    resp = client.post("/api/query", json={"query": "And lesson 2?", "session_id": "existing"})

    assert resp.status_code == 200
    assert resp.json()["session_id"] == "existing"
    mock_rag.session_manager.create_session.assert_not_called()
    mock_rag.query.assert_called_once_with("And lesson 2?", "existing")


def test_query_source_without_url_serializes_as_null(client, mock_rag):
    mock_rag.query.return_value = ("ok", [{"text": "Some Course"}])

    resp = client.post("/api/query", json={"query": "q"})

    assert resp.json()["sources"] == [{"text": "Some Course", "url": None}]


def test_query_with_no_sources(client, mock_rag):
    mock_rag.query.return_value = ("Hello!", [])

    resp = client.post("/api/query", json={"query": "hi"})

    assert resp.status_code == 200
    assert resp.json()["sources"] == []


@pytest.mark.parametrize(
    "body",
    [{}, {"session_id": "s"}, {"query": None}, {"query": ["not", "a", "string"]}],
    ids=["empty", "missing-query", "null-query", "list-query"],
)
def test_query_rejects_invalid_body(client, mock_rag, body):
    resp = client.post("/api/query", json=body)

    assert resp.status_code == 422
    mock_rag.query.assert_not_called()


def test_query_rejects_non_json_body(client, mock_rag):
    resp = client.post("/api/query", content="not json", headers={"Content-Type": "application/json"})

    assert resp.status_code == 422
    mock_rag.query.assert_not_called()


def test_query_auth_error_maps_to_502(client, mock_rag):
    mock_rag.query.side_effect = _api_error(anthropic.AuthenticationError, 401)

    resp = client.post("/api/query", json={"query": "q"})

    assert resp.status_code == 502
    assert "ANTHROPIC_API_KEY" in resp.json()["detail"]


def test_query_api_error_maps_to_502(client, mock_rag):
    mock_rag.query.side_effect = _api_error(anthropic.RateLimitError, 429)

    resp = client.post("/api/query", json={"query": "q"})

    assert resp.status_code == 502
    assert resp.json()["detail"].startswith("AI service error:")


def test_query_unexpected_error_maps_to_500(client, mock_rag):
    mock_rag.query.side_effect = RuntimeError("vector store down")

    resp = client.post("/api/query", json={"query": "q"})

    assert resp.status_code == 500
    assert resp.json() == {"detail": "vector store down"}


def test_query_get_does_not_reach_handler(client, mock_rag):
    # GET doesn't match the POST route, so it falls through to the static mount
    # on "/" (404) rather than producing a 405, same as the real app.
    assert client.get("/api/query").status_code == 404
    mock_rag.query.assert_not_called()


# --- GET /api/courses --------------------------------------------------------

def test_courses_returns_stats(client, mock_rag):
    resp = client.get("/api/courses")

    assert resp.status_code == 200
    assert resp.json() == {"total_courses": len(COURSE_TITLES), "course_titles": COURSE_TITLES}
    mock_rag.get_course_analytics.assert_called_once_with()


def test_courses_empty_catalog(client, mock_rag):
    mock_rag.get_course_analytics.return_value = {"total_courses": 0, "course_titles": []}

    resp = client.get("/api/courses")

    assert resp.json() == {"total_courses": 0, "course_titles": []}


def test_courses_error_maps_to_500(client, mock_rag):
    mock_rag.get_course_analytics.side_effect = RuntimeError("chroma unavailable")

    resp = client.get("/api/courses")

    assert resp.status_code == 500
    assert resp.json() == {"detail": "chroma unavailable"}


def test_courses_malformed_analytics_maps_to_500(client, mock_rag):
    mock_rag.get_course_analytics.return_value = {"total_courses": 1}  # no course_titles

    assert client.get("/api/courses").status_code == 500


# --- DELETE /api/session/{id} ------------------------------------------------

@pytest.mark.parametrize("deleted", [True, False])
def test_delete_session(client, mock_rag, deleted):
    mock_rag.session_manager.delete_session.return_value = deleted

    resp = client.delete("/api/session/abc")

    assert resp.status_code == 200
    assert resp.json() == {"session_id": "abc", "deleted": deleted}
    mock_rag.session_manager.delete_session.assert_called_once_with("abc")


# --- GET / (static frontend) -------------------------------------------------

def test_root_serves_index_html(client):
    resp = client.get("/")

    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    assert resp.text == INDEX_HTML


def test_unknown_static_path_is_404(client):
    assert client.get("/does-not-exist.js").status_code == 404


def test_api_routes_take_precedence_over_static_mount(client, mock_rag):
    # The static mount is on "/", so it must not swallow API routes.
    assert client.get("/api/courses").status_code == 200
    mock_rag.get_course_analytics.assert_called_once()
