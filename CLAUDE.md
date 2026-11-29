# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project

A RAG chatbot that answers questions about course materials. FastAPI backend + vanilla JS frontend (no build step), ChromaDB vector store, Anthropic Claude for generation. Requires `ANTHROPIC_API_KEY` in `.env` at the repo root.

## Commands

Always use `uv` (Python 3.13+); do not use pip directly.

```bash
uv sync                          # install deps (incl. dev group: pytest, black, isort, flake8)
./run.sh                         # start server on :8000 (cd backend && uvicorn --reload)

# Tests — must run from backend/ (tests import modules as top-level, e.g. `from tests.conftest import ...`)
cd backend && uv run pytest -q
cd backend && uv run pytest tests/test_search_tools.py::test_name -q   # single test
cd backend && RUN_LIVE=1 uv run pytest -q    # also run @live tests (real ChromaDB / real API)

# Code quality — scripts run from anywhere (they cd to the repo root)
./scripts/format.sh              # auto-fix: isort + black
./scripts/lint.sh                # check only: isort --check, black --check, flake8
./scripts/quality.sh             # lint.sh + pytest; run before committing
```

- Formatting: black (line length 88) + isort (`profile = "black"`), configured in `pyproject.toml`; flake8 in `.flake8`. Run `./scripts/format.sh` after editing Python files.
- Web UI: http://localhost:8000, API docs: http://localhost:8000/docs
- The server must be started from `backend/`: paths like `../docs`, `../frontend` and `./chroma_db` are relative to it.

## Architecture

Request flow for `POST /api/query`:

1. `app.py` creates a session if none was given, then calls `RAGSystem.query()`.
2. `rag_system.py` (orchestrator) pulls history from `SessionManager` and calls `AIGenerator.generate_response()` with the tool definitions from `ToolManager`.
3. `ai_generator.py` makes the first Claude call with `tool_choice: auto`. If Claude returns `stop_reason == "tool_use"`, it runs the tools via `ToolManager` and makes **one** follow-up call (tools must still be passed because messages contain tool_use/tool_result blocks). There is no multi-round tool loop; the system prompt limits Claude to one search per query.
4. `search_tools.py`: `CourseSearchTool.execute()` calls `VectorStore.search()`, formats results with `[Course - Lesson N]` headers, and stores UI sources (`{"text", "url"}`) in `last_sources`. `RAGSystem` reads them via `ToolManager.get_last_sources()` and then resets them. This side channel is how sources reach the API response; Claude's text doesn't carry them.

Vector store (`vector_store.py`) uses two ChromaDB collections:
- `course_catalog`: one doc per course, ID = course title. Lessons are stored as a JSON string in metadata (`lessons_json`) because Chroma metadata can't hold lists. Used to fuzzy-resolve a user-supplied course name to an exact title via vector search (`_resolve_course_name`) and to look up course/lesson links.
- `course_content`: text chunks with `course_title` / `lesson_number` metadata, filtered by `_build_filter`.

Ingestion: on startup `app.py` loads `../docs/*.{txt,pdf,docx}` via `add_course_folder(clear_existing=False)`; courses whose title already exists in the catalog are skipped. So **editing an existing doc does not re-index it**: delete `backend/chroma_db/` (or use `clear_existing=True`) to rebuild.

Course document format, parsed by `document_processor.py`:
```
Course Title: <title>
Course Link: <url>
Course Instructor: <name>

Lesson 0: <lesson title>
Lesson Link: <url>
<content...>
```
Lesson text is split into sentence-based chunks (`CHUNK_SIZE`/`CHUNK_OVERLAP` in `config.py`). The first chunk of each lesson is prefixed with `Lesson N content:`.

Sessions (`session_manager.py`) are in-memory only, keep the last `MAX_HISTORY` exchanges, and are injected into the **system prompt** as plain text rather than as message turns.

All tunables (model, embedding model, chunk sizes, result limits, history length) live in `backend/config.py`.

## Tests

`backend/tests/conftest.py` provides a `MagicMock(spec=VectorStore)` fixture and helpers (`text_response`, `tool_use_response`) that fake Anthropic responses. Tests marked `@live` are skipped unless `RUN_LIVE=1`.
