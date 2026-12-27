#!/bin/bash
# Runs every acceptance test with nobody at the keyboard.
# Outcomes: build/results/results.xml (JUnit). Log: build/test.log.
set -u
cd "$(dirname "$0")" || exit 1
rm -rf build
mkdir -p build/results
python3 run_tests.py >build/test.log 2>&1
status=$?
tail -n 5 build/test.log
exit $status
