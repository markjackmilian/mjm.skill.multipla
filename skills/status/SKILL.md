---
name: status
description: Use when you need to know whether the platforms of a multipla repository are aligned with the functional spec. Builds the scenario by platform matrix and explains every gap, failure and orphan test.
---

# multipla: status

Report whether every acceptance scenario has a passing test on every platform it applies to.

## Platforms and languages

Run this before anything else, and again whenever you need a platform's agent, test command or logs:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/platforms.py" active .
```

It lists the active platforms of this repository, each with its key, whether it has a pack, its agent, its test command and its logs, then the skills each agent works with, and the two languages. The folder of a platform has the name of its key. Never assume which platforms a repository has: one has a single platform, another has several from different families. Handle every platform the same way, with or without a pack: only the agent differs.

If it exits with 2 there is nothing to work on: show the message and stop. When the message says that `multipla.json` was not found, this is not a multipla repository: suggest `/multipla:init`.

Talk to the user in the language `conversation_language` names; when it is not set, use the language the user writes in. Whatever is written in `spec/` is in the language `spec_language` names. The two can differ.

## Steps

1. List the platforms as **Platforms and languages** says.

2. Ask whether to run the tests first. The check only reads the results of the last run, and what changed after that run shows as `outdated`. If the user agrees, run the test command of every active platform, in the background, and wait for them to finish; a foreground command is cut off after 10 minutes.

3. Run the check:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
   ```

4. Show the matrix it prints. It is also saved in `trace/report.md`.

5. Explain each problem and what fixes it. The matrix labels follow `spec_language`; in Italian they are, in the order of the table, `manca`, `fallisce`, `non eseguito`, `superato` and `Test senza scenario`.

   | Status | Meaning | Next step |
   |---|---|---|
   | missing | The scenario has no test on that platform | `/multipla:feature`, which offers to realign the repository before anything else |
   | fail | The test exists and fails | `/multipla:fix` |
   | not run | The test exists but the last run has no result for it | Run the platform's test command. If it is still not run afterwards, read that platform's logs: the build failed or the test was skipped |
   | outdated | The result no longer counts. The list under the matrix says why: a file of the platform changed after the last run, or the text of the scenario changed after its test was written | For a file, run the platform's test command. For a scenario, `/multipla:feature`, which offers to realign the repository before anything else |
   | test without a scenario | A test refers to no scenario, or to one that does not apply | `/multipla:feature`: it has the platform agent delete the test, or adds the scenario |

   Exit code 2 means the repository itself is broken (no scenarios, a malformed scenario heading, a duplicated scenario ID, an unreadable file, a platform with no pack and no contract). Report the message as it is.

6. Then look at how the screens look:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .
   ```

   When it says that the app has no visual references, say nothing about looks, pictures or references to the user. Otherwise show the table and explain what is not approved. In Italian the labels are, in the order of the table below, `manca`, `da rivedere` and `cambiato`.

   | Status | Meaning | Next step |
   |---|---|---|
   | missing | There is no capture to look at; the list under the table says why | `/multipla:feature`, which offers to realign the repository before anything else |
   | to review | The user has not seen this look yet | `/multipla:feature`, which has it reviewed and asks for approval. `trace/ui/review.html` shows it now |
   | changed | The screen, its reference or the brand changed after the approval | The same |

   Exit code 2 means the references cannot be read. Report the message as it is.

7. When `port/map.json` is there, an existing app is or was being brought over. Run its check:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/porting.py" .
   ```

   When it says that the port was closed, say nothing about it. Exit code 0 on a port that is not closed means that only closing it is left: say so. Exit code 1 means that something is open: tell the user, feature by feature and without entry IDs, how much is still to decide, to bring over and to align, then anything else the check reports as open, such as files nobody accounted for or an old app that changed, and that asking to go on with the port continues it. When the old app is not on this machine, say that the old app itself could not be checked, and give the rest. Exit code 2 means the map or the repository is broken. Report the message as it is.

8. Change nothing. This skill only reports.
