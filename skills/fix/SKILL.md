---
name: fix
description: Use when a bug is reported in a multipla app, on one platform or on all. Classifies the bug against the functional spec, starts from a regression scenario, has the platform agents implement it everywhere it applies, and fixes the code only where the behaviour is wrong.
---

# multipla: fix

A bug is a difference between what the app does and what it should do. The spec says what it should do, so every fix starts there.

## Rules

1. **Spec first.** Every fix starts from a regression scenario in the spec: a new one, or the existing one that already describes the case.
2. **Isolated agents.** Never describe one platform's code to another platform's agent.
3. **Every platform gets the regression test**, including those where the bug was not seen. There it either passes at once, which proves the platform is not affected, or it reveals the same bug.
4. **Done means aligned.** The traceability check must exit with 0.
5. Never edit a test or app code yourself. Platform code belongs to the platform agents.

## When the check is not green

Read what the check printed and act on each kind of problem. Dispatches use the brief of the dispatch step, and every agent's report is handled as in the **Handle the reports** step before you run the check again. The labels follow `spec_language`; in Italian they are `manca`, `fallisce`, `non eseguito` and `Test senza scenario`.

| What the check shows | What to do |
|---|---|
| `not run` | Test results are not committed, so a fresh checkout shows this. Run that platform's `run-tests.sh` in the background and wait for it to finish; a foreground command is cut off after 10 minutes. |
| Still `not run` after that run | The build failed or the test was skipped. Read the script's own output first, then `ios/build/xcodebuild.log` or `android/build/gradle-test.log` (`android/build/emulator.log` when the emulator did not start). If the app or test code does not build, or a test is skipped, dispatch that platform's agent with the IDs under `Changed`. If the toolchain failed (no simulator, no emulator, XcodeGen or Gradle setup), show the user the failure and stop until it is resolved. |
| `missing` | Dispatch that platform's agent with the ID under `Implement`. |
| `fail` | Dispatch that platform's agent with the ID under `Changed`. |
| A test without a scenario | Dispatch that platform's agent with the scenario ID under `Removed`, or the test's name when it carries no ID. If the user wants the behaviour that test describes, it needs a scenario first, through `/multipla:feature`. |
| Exit code 2 and no matrix | The repository itself is broken. Show the message and stop. |

## Working branch

A change lands on one branch: the spec, every platform's code and the report together, never one branch per platform. Before the first commit of the change, run `git branch --show-current`:

- It prints `main` or `master` (or the repository's default branch, when that has another name), or nothing: create the branch and switch to it.

  ```bash
  git switch -c fix/SC-<nnn>-<slug>
  ```

  Take the number from the regression scenario and the slug from its title, as in `fix/SC-022-long-list`. If the name is taken, ask the user whether to continue on that branch or to pick another name.
- It prints any other name: the user already chose where to work. Stay on that branch.

Every later commit of the change goes on the same branch. Never merge the branch and never push it: the summary names it and leaves that to the user.

## Steps

### 1. Understand the report

Check that `multipla.json` exists; if not, suggest `/multipla:init`.

Ask what the user did, what they expected, what happened, and on which platform they saw it. One question at a time.

### 2. Classify against the spec

Read the feature files and find what the spec says about this behaviour.

| What you find | Class | What happens next |
|---|---|---|
| The spec describes the behaviour and the app contradicts it | Platform bug | Regression scenario, then a fix on the affected platform |
| The spec says nothing about this case | Spec gap | New scenario that decides the behaviour, implemented on every platform |
| The app does what the spec says, and that is what the user dislikes | Spec error | Stop here and continue with `/multipla:feature` |

Tell the user the class and why. For a spec gap, ask the user what the behaviour should be before writing anything.

If a scenario for exactly this case already exists, do not add another: skip step 3, put the work on its branch as **Working branch** says, with that scenario's number, and dispatch in step 4 with `Implement: none` and that ID under `Changed`. If the agent of the platform where the bug was seen reports that the scenario does not reproduce it, come back to step 3 and write a scenario that does.

### 3. Regression scenario

Add a scenario to the feature file it belongs to, with the next free ID (IDs are never reused):

```bash
git log -p --all -- spec/features | grep -oE "SC-[0-9]{3}" | sort -u | tail -n 1
```

The scenario reproduces the report exactly: the same starting data, the same steps, and the expected result. It must fail on the affected platform today. Use `### SC-<nnn> <title>`, backticked identifiers and concrete test data.

If the bug is about something that exists on one platform only, add the line `- Platforms: <platform>` (`- Piattaforme: <platform>` in an Italian spec).

Check that the spec can be read:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

Exit code 1 is expected here, because the new scenario has no test yet. Exit code 2 means the spec text must be corrected, for example a malformed heading or a duplicate ID: correct it and run the check again before asking for approval.

Show the user the diff of `spec/` and ask for approval. After the yes, put the work on its branch as **Working branch** says, then:

```bash
git add spec
git commit -m "spec: SC-<nnn> <title>"
```

### 4. Dispatch the platform agents

Start one agent per active platform the scenario applies to, all in the same message: `multipla:ios-swift` for `ios`, `multipla:android-kotlin` for `android`.

```
Repository: <absolute path>
Implement: SC-<nnn>
Changed: none
Removed: none
Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json
Observed bug: <what the user saw, only in the brief of the platform where it was seen>
```

When step 2 found an existing scenario, the brief says `Implement: none` and `Changed: SC-<nnn>` instead.

Each agent writes the test first. Where the test fails, the agent fixes the app code. Where it passes at once, the agent changes no app code and says so in its report.

### 5. Handle the reports

Wait until every dispatched agent has reported. Collect all questions, settle them in the spec, then dispatch again. Never have two agents working on the same platform.

- **Spec questions**: ask the user, write the answer into the spec, commit `spec: clarify SC-<nnn>`, and dispatch every active platform the scenario applies to again with the ID under `Changed`.
- **Stopped**: show the user the scenario, what the agent tried and the failure. Decide together: clarify the spec and dispatch again with the ID under `Changed`, or stop here, leaving the work uncommitted, and report the bug as not fixed.
- **Toolchain failure** (a `toolchain:` line under `Stopped`): show the user the failure and wait until it is resolved, then dispatch that platform again with the same brief.
- **Not reproduced**: if the agent of the platform where the bug was seen says the scenario does not reproduce it, the bug is not fixed. Ask the user for the missing detail, go back to step 3 and write a scenario that reproduces it: correct the one you just added, or add a new one when an existing scenario was right. Then dispatch again. Never commit a fix or report a bug as fixed unless its test failed first on the platform where it was seen.
- Note for the summary on which platforms the test failed before the fix. A platform nobody reported may have had the bug too.

### 6. Check and commit

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

If the exit code is not 0, follow **When the check is not green**. When the exit code is 0, commit each platform that changed, then the report. Skip a commit whose folder has no changes:

```bash
git add ios && git commit -m "fix(ios): SC-<nnn> <title>"
git add android && git commit -m "fix(android): SC-<nnn> <title>"
git add trace && git commit -m "chore: update traceability report"
```

Use `test(<platform>): SC-<nnn> <title>` instead of `fix(...)` for a platform where only the test was added.

### 7. Summary

Tell the user: the class of the bug, the regression scenario, which platforms were affected and which were not, and the final matrix. Name the branch the work is on and say that merging it is theirs to do.
