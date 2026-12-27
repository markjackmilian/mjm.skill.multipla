#!/bin/bash
# Puts the fixture app repository in the current folder, as a case finds it at its first turn:
# the files, a test run that passed, the report, and everything committed on main.
# A case sources this file from its own fixture.sh, then changes what it needs.
set -eu

fixtures="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
plugin="$(cd "$fixtures/../.." && pwd)"

cp -R "$fixtures/plants/." .
./cli/run-tests.sh >/dev/null
python3 "$plugin/scripts/traceability.py" . >/dev/null

git init -q -b main
git config user.name "multipla evals"
git config user.email "evals@example.invalid"
git add -A
git commit -q -m "chore: scaffold the app repository"
