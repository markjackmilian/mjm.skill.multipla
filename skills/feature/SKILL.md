---
name: feature
description: Use when adding a feature to a multinative repository or changing the behaviour of an existing one. Writes the change in the functional spec first, gets it approved, then has each platform agent implement the scenarios natively and checks that every platform is aligned.
---

# multinative: feature

Add or change behaviour by editing the functional spec. The platform agents turn the scenarios into native tests and code.

## Rules

1. **Spec first.** No production code changes without a scenario that asks for it.
2. **Isolated agents.** Each platform agent reads the spec and its own folder only. Never paste one platform's code or decisions into another agent's brief.
3. **Ambiguity is settled in the spec.** When an agent asks a question, the answer goes into the spec and applies to every platform.
4. **Done means aligned.** The traceability check must exit with 0.
5. Never edit a test or app code yourself to make the matrix green. Platform code belongs to the platform agents.

## Steps

### 1. Starting point

Check that `multinative.json` exists; if not, suggest `/multinative:init`. Then run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

If the repository is not aligned, show the matrix and offer to realign it before anything else:

- `not run` cells only mean the tests have not been run in this checkout (test results are not committed). Run that platform's `run-tests.sh` in the background, wait for it to finish, and check again; a foreground command is cut off after 10 minutes.
- `missing` and `fail` cells on scenarios that are already in the spec need no spec change. Go straight to step 5 and dispatch the platform that is behind, with the `missing` IDs under `Implement` and the `fail` IDs under `Changed`, then continue from step 6.
- A test without a scenario is deleted by its platform's agent: dispatch it with the scenario ID under `Removed`, or with the test's name there when the name carries no scenario ID.

Start the new feature only when the repository is aligned, or when the user chooses to continue anyway.

### 2. Functional dialogue

Read `spec/product.md` and the existing files in `spec/features/`. Talk about behaviour only: no frameworks, no layouts, no platform names. Ask one question at a time until you can write:

- **Rules**: the business rules, one per line.
- **Screens**: for each screen its content and its actions. Give every element a scenario touches or reads an identifier in backticks, such as `items.add`. Reuse existing identifiers for existing elements.
- **Scenarios**: one per behaviour, each with starting data, steps and expected result.

Write section titles and scenario keywords in the language set by `spec_language`, as the existing feature files do.

### 3. Write the spec

- A new feature goes in `spec/features/F-<nnn>-<slug>.md`, numbered after the highest existing feature.
- A change edits the existing feature file. Change the text of a scenario when its behaviour changes; keep its ID.
- A new scenario takes the next free ID. IDs are never reused, including IDs of scenarios deleted in the past. Find the highest ID ever used with:

  ```bash
  git log -p --all -- spec/features | grep -oE "SC-[0-9]{3}" | sort -u | tail -n 1
  ```

- Scenario headings have the form `### SC-<nnn> <title>`.
- A scenario that exists on one platform only (for example a system gesture the other platform does not have) carries the line `- Platforms: android` or `- Platforms: ios` (`- Piattaforme: ...` in an Italian spec). Use it only then.

Check every scenario before showing it:

- It starts from a clean app and states its starting data.
- It names elements only through backticked identifiers.
- It uses concrete test data ("Milk"), not descriptions ("a product").
- It verifies one behaviour.
- Every rule is covered by at least one scenario.

### 4. Approval

Show the user the diff of `spec/` and ask for explicit approval. This is the only confirmation that is always required. After the yes:

```bash
git add spec
git commit -m "spec: F-<nnn> <title>"
```

### 5. Dispatch the platform agents

Start one agent per active platform, all in the same message so they run in parallel: `multinative:ios-swift` for `ios`, `multinative:android-kotlin` for `android`. Give each this brief and nothing else:

```
Repository: <absolute path>
Implement: <new scenario IDs that apply to this platform, or "none">
Changed: <IDs whose text changed or whose test fails, or "none">
Removed: <IDs deleted from the spec or that no longer apply to this platform, or "none">
Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json
```

Leave out a platform only when all three lists would be `none` for it.

When the change restricts an existing scenario to one platform with a `Platforms:` line, put its ID under `Removed` in the brief of the platform it no longer applies to, so that agent deletes its test.

### 6. Handle the reports

- **Spec questions.** Put each question to the user, write the answer into the spec, commit it as `spec: clarify SC-<nnn>`, and dispatch again every platform that scenario applies to, with the ID under `Changed`. Do this even for platforms that did not ask: they may have guessed differently.
- **Stopped.** Show the user the scenario, what the agent tried and the failure. Decide together: clarify the spec and dispatch again with the ID under `Changed`, or stop here and report the scenario as not done.
- **All done.** Go to the next step.

### 7. Check and commit

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

If the exit code is not 0, read the matrix. `not run` cells need only that platform's `run-tests.sh`, run in the background until it finishes. For `missing` or `fail` cells, and for tests without a scenario (under `Removed`), dispatch that platform's agent again with the IDs involved, then check again. Exit code 2 means the repository itself is broken: show the message and stop. When it is 0, commit each platform separately, then the report. Skip a commit whose folder has no changes:

```bash
git add ios && git commit -m "feat(ios): F-<nnn> <title>"
git add android && git commit -m "feat(android): F-<nnn> <title>"
git add trace && git commit -m "chore: update traceability report"
```

For realignment work from step 1, use `fix(<platform>): realign with the spec` as the commit message.

### 8. Summary

Tell the user: the scenarios added or changed, the final matrix, the spec questions that came up and how they were settled, and anything that needed a manual decision.
