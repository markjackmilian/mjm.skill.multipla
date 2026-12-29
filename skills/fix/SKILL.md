---
name: fix
description: Use when a bug is reported in a multipla app, on one platform or on all. Classifies the bug against the functional spec, starts from a regression scenario, has the platform agents implement it everywhere it applies, and fixes the code only where the behaviour is wrong.
---

# multipla: fix

A bug is a difference between what the app does and what it should do. The spec says what it should do, so every fix starts there.

## Rules

1. **Spec first.** Every fix starts from a regression scenario in the spec: a new one, or the existing one that already describes the case. The one exception is a look that a reference already decides: the reference is its check.
2. **Isolated agents.** Never describe one platform's code to another platform's agent.
3. **Every platform gets the regression test**, including those where the bug was not seen. There it either passes at once, which proves the platform is not affected, or it reveals the same bug. Here too a look that a reference already decides is the exception: it has no test.
4. **Done means aligned.** The traceability check must exit with 0, and so must the check of **The look of the screens**.
5. Never edit a test or app code yourself. Platform code belongs to the platform agents.

## Platforms and languages

Run this before anything else, and again whenever you need a platform's agent, test command or logs:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/platforms.py" active .
```

It lists the active platforms of this repository, each with its key, whether it has a pack, its agent, its test command and its logs, then the skills each agent works with, and the two languages. The folder of a platform has the name of its key. Never assume which platforms a repository has: one has a single platform, another has several from different families. Handle every platform the same way, with or without a pack: only the agent differs.

If it exits with 2 there is nothing to work on: show the message and stop. When the message says that `multipla.json` was not found, this is not a multipla repository: suggest `/multipla:init`.

Talk to the user in the language `conversation_language` names; when it is not set, use the language the user writes in. Whatever is written in `spec/` is in the language `spec_language` names. The two can differ.

## When the check is not green

Read what the check printed and act on each kind of problem. Dispatches use the brief of the dispatch step, and every agent's report is handled as in the **Handle the reports** step before you run the check again. The labels follow `spec_language`; in Italian they are `manca`, `fallisce`, `non eseguito`, `superato` and `Test senza scenario`.

| What the check shows | What to do |
|---|---|
| `not run` | Test results are not committed, so a fresh checkout shows this. Run that platform's test command in the background and wait for it to finish; a foreground command is cut off after 10 minutes. |
| Still `not run` after that run | The build failed or the test was skipped. Read the command's own output first, then that platform's logs. If the app or test code does not build, or a test is skipped, dispatch that platform's agent with the IDs under `Changed`. If the toolchain failed (a device that does not start, a build tool that is not set up), show the user the failure and stop until it is resolved. |
| `outdated`, and the list under the matrix names a file | The last run is older than the code, so it says nothing about it. Run that platform's test command, as for `not run`. If the same file is named again after the run, the run itself writes it: tell the user, and add it to that platform's `.gitignore` with their consent. |
| `outdated`, and the list under the matrix names the scenario | The spec changed after the test was written, for example in a change that was interrupted. Dispatch that platform's agent with the ID under `Changed`. |
| `missing` | Dispatch that platform's agent with the ID under `Implement`. |
| `fail` | Dispatch that platform's agent with the ID under `Changed`. |
| A test without a scenario | Dispatch that platform's agent with the scenario ID under `Removed`, or the test's name when it carries no ID. If the user wants the behaviour that test describes, it needs a scenario first, through `/multipla:feature`. |
| Exit code 2 and no matrix | The repository itself is broken. Show the message and stop. |

## The look of the screens

A screen can have visual references: named pictures, such as `cart.full.light`, that say how it must look. Run this check after the matrix is green, before the platforms are committed:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .
```

It exits with 0 when every look is approved, 1 when one is not, 2 when the references cannot be read or a picture contradicts its source: then correct what the message names, wherever it says (a layout file, a picture, the `Reference` line of a scenario or `trace/ui/notes.json`), and run it again. When the correction changes what a screen should look like, it is the user's to approve. The labels follow `spec_language`; in Italian they are `approvato`, `da rivedere`, `cambiato` and `manca`.

Many repositories have no references. When the check exits with 0 and says there are none, go on and say nothing about looks, pictures or references to the user.

When it exits with 1:

1. **`missing`.** The list under the table says why. No scenario names the reference: add the line `- Reference: <reference>` to the scenario that reaches that state, or write that scenario, with the user's approval as for any change of the spec. No captures folder in the contract: add `"captures": "<platform key>/build/captures"` to that platform's contract in `multipla.json`, show it to the user and commit it as `chore: contract of <platform key>`. No capture, or one older than the code: run that platform's test command. Where a capture is still not there after the run, dispatch that platform's agent with the scenario under `Changed`.
2. **`to review` and `changed`.** The list under the table gives, for each pair, its files and a short digest of its capture. Start one `multipla:ui-reviewer` agent per pair, all in the same message, with this brief and nothing else:

   ```
   Repository: <absolute path>
   Platform: <platform key>
   Reference: <reference>
   Picture: <the reference file of the list, or "none">
   Capture: <the capture file of the list>
   Layout: <the layout file of the list>
   ```

   Read `Unclear` in every report, whatever the verdict says, "same" included:

   - **A file was missing or could not be read.** Put that right and have the pair reviewed again. A pair that was not compared is never shown as reviewed.
   - **A doubt.** A difference the reviewer is not sure of is a note for the user, never a defect to send back.
   - **The picture and the words disagree.** When the picture and the words of the layout disagree, ask the user which one holds; never choose between them yourself. When the words themselves say that the picture differs there, the user has already answered: the words hold, the picture stays, and nothing is asked. Then do what the answer asks, and have the pair reviewed again:
     - The picture holds: correct the words.
     - The user gives a new picture: follow **A new picture**.
     - The words hold and there is no new picture: follow **Setting a picture aside**.

3. **Defects.** A size or a color in a report is an estimate: measure it on the pixels of both pictures before it goes back to an agent or into the words. Do the same when two reports contradict each other. Without a picture, measure the capture against the words. Do not send back a defect the agent reported on a `look:` line, one already visible in the capture approved before (`trace/ui/<platform key>/<reference>.png`) that this change did not ask to alter, or one already visible in the capture the user saw on the page and did not name: it is a note for the user, who accepts it or asks for another attempt. For the others, dispatch the platform's agent again with `Implement: none`, `Changed: none`, `Removed: none` and one line `Look: <reference>: <the defects, with the values you measured in place of the estimates>` per reference, then run both checks again. After the first round, review again only the pairs whose capture or reference changed since their last review: a capture whose digest is still the one of its last review did not change. After three rounds on the same reference stop correcting and let the user choose: accept it as it is; try again in their words, with the count starting over; change the words or the picture; or stop here, with the work uncommitted, and say so.
4. **What is left.** Keep each difference that remains for the user, the reviewer's allowed ones and the agent's `look:` notes too. Write them in the language the user talks:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" . --note <platform key> <reference> "<difference>"
   ```

   Keep the double quotes around the text, and write no backtick, dollar sign, backslash or double quote in it, because the shell would change it: an identifier is written plain, as in cart.title. Repeat `--note` in the same command to record several differences.

   This command exits with 0 once the note is recorded, also while the look is not approved. A note is for what the user should see on the page: never write one to try the command.

5. **The user approves.** Ask the user to open `trace/ui/review.html`, which shows every pair side by side with its differences. Only the user approves a look, also when the reviewer found nothing. When they have answered, in this order:

   - **First record what they accept**, before any new dispatch or test run, because a new run replaces the captures they saw:

     ```bash
     python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" . --approve <platform key> <reference> <reference>
     ```

     One command per platform: its key first, then the references with spaces between them. It exits with 1 while other looks are not approved yet: that does not mean that it failed. What it could not record is on a line that says `was not approved`.
   - **Only then send back, of what they saw, only what they named**: it goes back to step 3 in their words, and show the page again afterwards. The rest of what they saw is not corrected further, also in a pair they accept except for one point, but it is approved only when they say so, and the layout gains only what they named.
   - **More than look**: when what they ask changes what the app does, such as following the text size of the system, it is a change of the spec like any other: show the rule and the scenario, wait for the yes, and dispatch the scenario under `Implement` or `Changed`, not as a `Look` line, to every platform unless they limit it.

**Setting a picture aside.** When a picture no longer says how the screen must look and the user gives no new one, the words take its place. In this order:

1. With the user's approval, add to the layout what the picture shows that still holds and the words do not say. When the brand changes, that is everything the picture shows apart from the changed values, such as measures, corners, sizes and order. When the spec itself is still to be approved, that approval is enough.
2. Set the picture aside. First commit the pictures of single platforms that are not committed yet, or keep a copy outside `spec/`: the command deletes them.

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" . --supersede <reference>
   ```

   It takes several references at once. It exits with 1 because looks are not approved now, not because it failed. The shared picture stays as `<state>.<mode>.superseded.png`, which nobody follows.

The reference is then reviewed again on every platform, and its earlier approvals lapse: tell the user. Once they approve the new look, each platform's capture becomes the picture of that platform.

**A new picture.** When the user gives a new picture for a reference that already exists, in this order:

1. Run the `--supersede` command of **Setting a picture aside**, without adding to the words.
2. Save the new picture as `spec/ui/<screen>/<state>.<mode>.png`.
3. In the table of the layout file, set `Source` to `captured`, and `Device` to the size of the device in the new picture.
4. Run the check of this section, which must not exit with 2, and tell the user that the earlier approvals lapsed.

A new picture for one platform only needs none of this: save it as `spec/ui/<screen>/<state>.<mode>.<platform key>.png`, in place of the one that is there, and leave `Source` as it is. Then only the approval of that platform lapses. When `Source` is `superseded`, the capture the user approves takes the place of that picture too. If the check exits with 2, do what its message says.

The approved captures are in `trace/ui/` and are committed with the report. Every edit of `spec/` made while following this section, and every picture an approval adds to `spec/ui/`, is committed as `spec: look of <screen>`, except the rule and the scenario of a request that is more than look: they are committed as any other change of the spec.

Both checks must exit with 0 right before the commit of the platforms: when a step of this section changed a scenario or the code, run the matrix again.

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

**Uncommitted work.** Before you change anything, look for work that is not committed yet:

```bash
git status --short -- . ':!trace'
```

When it prints something, the commits of this change would take that work with them. Show it to the user and ask what it is. Work of their own is theirs to commit or to set aside first. What an interrupted change left is finished and committed first, as a change of its own, starting from what the check shows. **What it left uncommitted in `spec/` was never approved**: show the diff and ask for the approval before any agent works on it, and after the yes put it on its branch, as **Working branch** says, and commit it as `spec: <summary>`. Go on only when the command prints nothing, or when the user says that the work belongs to this change.

List the platforms as **Platforms and languages** says.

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

**A bug in how a screen looks.** When the screen has a reference of that state and mode, compare the report with the words and the picture in `spec/ui/`, and with `spec/brand/tokens.json`. When there is none for them, propose one, which is added through `/multipla:feature`, or follow the table. If the app contradicts the reference it is a platform bug, and the reference already is its check: write no scenario. Before dispatching, run the check of **The look of the screens** first: it gives the status of each pair and its capture file. For an approved pair the capture is `trace/ui/<platform key>/<reference>.png`. When it says `missing`, run the platform's tests before deciding that the bug is not reproduced. When the bug is not visible in the capture it is not reproduced: ask for the mode, the state, the device and the text size. When it is, put the work on its branch with the number of the scenario that names the reference, and dispatch the affected platform with `Implement: none`, `Changed: none`, `Removed: none` and `Look: <reference>: <what the user saw>`. If the app looks as the reference says, it is a spec error.

### 3. Regression scenario

Add a scenario to the feature file it belongs to, with the next free ID (IDs are never reused):

```bash
git log -p --all -- spec/features | grep -oE "SC-[0-9]{3}" | sort -u | tail -n 1
```

The scenario reproduces the report exactly: the same starting data, the same steps, and the expected result. It must fail on the affected platform today. Use `### SC-<nnn> <title>`, backticked identifiers and concrete test data. Say what the user does in words that hold on every platform, such as "choose", "enter" and "open", not "tap", "click" or "swipe". Where a text follows the date, the language or the region of the device, state the day and the language it starts from.

For a spec gap, also write what was decided among the rules of the feature, the first section of its file: one line that holds for every case, not only for the data of the scenario. When a rule already there says otherwise, change that rule instead of adding a second one. What the rule says beyond the regression scenario gets a scenario of its own, also when the user adds it while approving: a rule without a scenario is checked on no platform. A platform bug contradicts what the spec already says, so it needs no new rule.

If the bug is about something that exists on some platforms only, add the line `- Platforms: <platform key>` with the keys of those platforms (`- Piattaforme: ...` in an Italian spec; in any other language keep the word `Platforms`).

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

Start one agent per active platform the scenario applies to, all in the same message. The platform list names the agent of each platform.

```
Repository: <absolute path>
Platform: <platform key>
Skills: <the skills the platform list gives for this platform, or "none">
Implement: SC-<nnn>
Changed: none
Removed: none
Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json, spec/ui/<screen>.md
Observed bug: <what the user saw, only in the brief of the platform where it was seen>
```

Name `spec/ui/<screen>.md` under `Read` for every screen whose references the scenarios or the `Look` lines of the brief name, and leave it out when there is none.

When step 2 found an existing scenario, the brief says `Implement: none` and `Changed: SC-<nnn>` instead.

Each agent writes the test first. Where the test fails, the agent fixes the app code. Where it passes at once, the agent changes no app code and says so in its report.

### 5. Handle the reports

Wait until every dispatched agent has reported. Never have two agents working on the same platform.

**Record what passed.** Do this for every platform that reported, before the spec changes again. It says that the tests of these scenarios were checked against the text the spec has now:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" . --confirm <platform key> <scenario ID> <scenario ID>
```

Give it the scenarios of the brief that the report lists as `pass`, and leave out a platform that has none. Never record a scenario its agent did not report as `pass`. The command also prints the matrix; an exit code of 1 is normal while reports are still open.

Collect all questions, settle them in the spec, then dispatch again.

- **Spec questions**: ask the user, write the answer into the spec, the rule as well as the scenario, commit `spec: clarify SC-<nnn>`, and dispatch every active platform the scenario applies to again with the ID under `Changed`.
- **Stopped**: show the user the scenario, what the agent tried and the failure. Decide together: clarify the spec and dispatch again with the ID under `Changed`, or stop here, leaving the work uncommitted, and report the bug as not fixed.
- **Toolchain failure** (a `toolchain:` line under `Stopped`): show the user the failure and wait until it is resolved, then dispatch that platform again with the same brief.
- **Not reproduced**: if the agent of the platform where the bug was seen says the scenario does not reproduce it, the bug is not fixed. Ask the user for the missing detail, go back to step 3 and write a scenario that reproduces it: correct the one you just added, or add a new one when an existing scenario was right. Then dispatch again. Never commit a fix or report a bug as fixed unless its test failed first on the platform where it was seen. A bug in the look has no failing test: it is reproduced when the reviewer or the user sees it in the capture taken before the fix, and it is not fixed when the pair was `approved` before the dispatch and is still `approved` right after the agent's run, before the user approves again, because then the screen did not change.
- **Choice note** (a `choice:` line under `Notes`): the agent decided something the user can notice and the spec does not state. It is a spec question that was answered without the user: put it to them and settle it in the spec as a spec question, also when the user keeps what the agent chose, because another platform would choose differently. Leave out what only one platform can have, such as how it answers a key it does not know. When the user says a point may differ between platforms, leave the spec as it is.
- **Skill note** (a `skill:` line under `Notes`): a skill the owner chose could not be used on this machine, and the agent worked without it. Tell the user which one, and ask whether to go on as it is, or to install it and dispatch that platform again with the same ID under `Changed`.
- **Contract note** (a `contract:` line under `Notes`, from a platform without a pack): the agent could not keep a value of its contract and built with the one it reports. Write that value in `multipla.json` yourself, show the user the change and commit it as `chore: contract of <platform key>`.
- Note for the summary on which platforms the test failed before the fix. A platform nobody reported may have had the bug too.

### 6. Check and commit

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

If the exit code is not 0, follow **When the check is not green**. When the exit code is 0, do what **The look of the screens** says until that check exits with 0 too. Then commit each platform that changed, with the first command once per platform, then the report. Skip a commit whose folder has no changes:

```bash
git add <platform key> && git commit -m "fix(<platform key>): SC-<nnn> <title>"
git add trace && git commit -m "chore: update traceability report"
```

Use `test(<platform key>): SC-<nnn> <title>` instead of `fix(...)` for a platform where only the test was added.

### 7. Summary

Tell the user: the class of the bug, the regression scenario (for a bug in the look without one, the reference and the approved look), which platforms were affected and which were not, and the final matrix. Name the branch the work is on and say that merging it is theirs to do.
