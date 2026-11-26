#!/bin/sh
# Run every check that must pass before a commit: lint, exporter tests,
# and a full Hugo build that fails on warnings.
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
"$V/hugo" build --gc --minify --panicOnWarning --destination public --cleanDestinationDir
