#!/bin/bash
# Run all quality checks: formatting/lint, then the test suite.
set -e
cd "$(dirname "$0")/.."

./scripts/lint.sh
echo "==> pytest"
(cd backend && uv run pytest -q)
echo "All quality checks passed."
