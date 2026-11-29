# Course Materials RAG System

A Retrieval-Augmented Generation (RAG) system designed to answer questions about course materials using semantic search and AI-powered responses.

## Overview

This application is a full-stack web application that enables users to query course materials and receive intelligent, context-aware responses. It uses ChromaDB for vector storage, Anthropic's Claude for AI generation, and provides a web interface for interaction.


## Prerequisites

- Python 3.13 or higher
- uv (Python package manager)
- An Anthropic API key (for Claude AI)
- **For Windows**: Use Git Bash to run the application commands - [Download Git for Windows](https://git-scm.com/downloads/win)

## Installation

1. **Install uv** (if not already installed)
   ```bash
   curl -LsSf https://astral.sh/uv/install.sh | sh
   ```

2. **Install Python dependencies**
   ```bash
   uv sync
   ```

3. **Set up environment variables**
   
   Create a `.env` file in the root directory:
   ```bash
   ANTHROPIC_API_KEY=your_anthropic_api_key_here
   ```

## Running the Application

### Quick Start

Use the provided shell script:
```bash
chmod +x run.sh
./run.sh
```

### Manual Start

```bash
cd backend
uv run uvicorn app:app --reload --port 8000
```

The application will be available at:
- Web Interface: `http://localhost:8000`
- API Documentation: `http://localhost:8000/docs`

test claude review


## Development

Code quality tools (black, isort, flake8) are installed with the dev dependencies via `uv sync`.

```bash
./scripts/format.sh    # auto-format code (isort + black)
./scripts/lint.sh      # check formatting and lint without changing files
./scripts/quality.sh   # all checks plus the test suite
```

## Running Tests

Tests use pytest (installed with the dev dependencies via `uv sync`). They must be run from the `backend/` directory, because the test modules import project modules as top-level imports.

```bash
cd backend

uv run pytest -q                                          # run all tests
uv run pytest tests/test_search_tools.py -q               # run a single test file
uv run pytest tests/test_search_tools.py::test_name -q    # run a single test
RUN_LIVE=1 uv run pytest -q                               # also run @live tests
```

Tests marked `@live` use the real ChromaDB / Anthropic API and are skipped unless `RUN_LIVE=1` is set (the API tests require `ANTHROPIC_API_KEY` in `.env`).
