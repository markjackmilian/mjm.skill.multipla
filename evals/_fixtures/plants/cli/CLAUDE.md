# Command line

The conventions of this platform. The agent of this platform reads them before every piece of work.

## Project
- Python 3.9 or later, standard library only. No third-party package.
- `plants.py` is the app: `python3 plants.py` opens the main screen, `python3 plants.py list` opens the plant list, `python3 plants.py add <name>` adds a plant.
- The data is one JSON file in the folder the variable `PLANTS_HOME` names, `~/.plants` when it is not set.

## Identifiers
Every element the spec names in backticks is printed as one line that starts with the identifier in square brackets, such as `[plants.item] Basil`. A test finds an element only through that prefix.

## Tests
- `tests/test_acceptance.py`, one test per scenario, named `test_SC<nnn>_<what_it_checks>`.
- A test runs the app as a separate process, as a person would, through the helper `run`, and reads what it prints. It never imports `plants.py`.
- Every test gets an empty `PLANTS_HOME` of its own.

## Running
`./run-tests.sh` runs every test, writes the outcomes in `build/results/results.xml` (JUnit) and the log in `build/test.log`, and exits with a code other than 0 when a test fails.

Add project-specific decisions below this line.
