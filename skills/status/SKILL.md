---
name: status
description: Use when you need to know whether the platforms of a multinative repository are aligned with the functional spec. Builds the scenario by platform matrix and explains every gap, failure and orphan test.
---

# multinative: status

Report whether every acceptance scenario has a passing test on every platform it applies to.

## Steps

1. Check that `multinative.json` exists in the current directory. If it does not, say this is not a multinative repository and suggest `/multinative:init`.

2. Ask whether to run the tests first. The check only reads the results of the last run, so a stale run gives a stale answer. If the user agrees, run `ios/run-tests.sh` and `android/run-tests.sh` for the active platforms, in the background, and wait for them to finish; a foreground command is cut off after 10 minutes.

3. Run the check:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
   ```

4. Show the matrix it prints. It is also saved in `trace/report.md`.

5. Explain each problem and what fixes it. The matrix labels follow `spec_language`; in Italian they are, in the order of the table, `manca`, `fallisce`, `non eseguito` and `Test senza scenario`.

   | Status | Meaning | Next step |
   |---|---|---|
   | missing | The scenario has no test on that platform | `/multinative:feature`, which offers to realign the repository before anything else |
   | fail | The test exists and fails | `/multinative:fix` |
   | not run | The test exists but the last run has no result for it | Run the platform's `run-tests.sh`. If it is still not run afterwards, read the platform's log, `ios/build/xcodebuild.log` or `android/build/gradle-test.log`: the build failed or the test was skipped |
   | test without a scenario | A test refers to no scenario, or to one that does not apply | `/multinative:feature`: it has the platform agent delete the test, or adds the scenario |

   Exit code 2 means the repository itself is broken (no `multinative.json`, no scenarios, a malformed scenario heading, a duplicated scenario ID, an unreadable file). Report the message as it is.

6. Change nothing. This skill only reports.
