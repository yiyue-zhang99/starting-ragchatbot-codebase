#!/bin/bash
# Auto-format Python code (isort for imports, then black).
set -e
cd "$(dirname "$0")/.."

echo "==> isort"
uv run isort backend main.py
echo "==> black"
uv run black backend main.py
echo "Formatting complete."
