#!/bin/sh
# Run every check that must pass before a commit: lint, Python and
# Worker tests, a full Hugo build that fails on warnings, and a check of
# the built site's internal links.
set -eu
cd "$(dirname "$0")/.."
# The Docker image sets VENV to its own venv outside the bind mount.
V="${VENV:-.venv}/bin"
if [ ! -x "$V/hugo" ]; then
    echo "No venv: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
    exit 1
fi
"$V/ruff" check tools
"$V/ruff" format --check tools
"$V/pytest" -q tools
if command -v node >/dev/null 2>&1; then
    node --test worker/*.test.js
else
    echo "SKIPPED: Worker tests (node not found); run them on the host" >&2
fi
# A build of its own: a running `hugo server` may be writing public/.
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
"$V/hugo" build --gc --minify --panicOnWarning --destination "$out"
"$V/python" tools/verify/check_links.py "$out"
