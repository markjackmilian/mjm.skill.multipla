---
name: feature
description: Use when adding a feature to a multipla repository, or changing the behaviour of an existing one, how a screen looks or the brand colors. Writes the change in the functional spec first, gets it approved, then has each platform agent implement the scenarios natively and checks that every platform is aligned.
---

# multipla: feature

Add or change behaviour, the look of a screen or the brand, by editing the functional spec. The platform agents turn the scenarios into native tests and code, and the brand tokens into the native theme.

## Rules

1. **Spec first.** No production code changes without a scenario, a visual reference or a brand token that asks for it.
2. **Isolated agents.** Each platform agent reads the spec and its own folder only. Never paste one platform's code or decisions into another agent's brief.
3. **Ambiguity is settled in the spec.** When an agent asks a question, the answer goes into the spec and applies to every platform.
4. **Done means aligned.** The traceability check must exit with 0, and so must the check of **The look of the screens**.
5. Never edit a test or app code yourself to make the matrix green. Platform code belongs to the platform agents.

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
  git switch -c feature/F-<nnn>-<slug>
  ```

  Take the number and the slug from the feature file. For a change to an existing feature add a few words on the change, as in `feature/F-002-delete-item`. For a brand-only change use `feature/brand-<summary>`. If the name is taken, ask the user whether to continue on that branch or to pick another name.
- It prints any other name: the user already chose where to work. Stay on that branch.

Every later commit of the change goes on the same branch. The realignment commits of step 1 are not part of the change: they stay on the branch you started from. Never merge the branch and never push it: the summary names it and leaves that to the user.

## Steps

### 1. Starting point

**Uncommitted work.** Before you change anything, look for work that is not committed yet:

```bash
git status --short -- . ':!trace'
```

When it prints something, the commits of this change would take that work with them. Show it to the user and ask what it is. Work of their own is theirs to commit or to set aside first. What an interrupted change left is finished and committed first, as a change of its own, starting from what the check shows. **What it left uncommitted in `spec/` was never approved**: show the diff and ask for the approval before any agent works on it, and after the yes put it on its branch, as **Working branch** says, and commit it as `spec: <summary>`. Go on only when the command prints nothing, or when the user says that the work belongs to this change.

List the platforms as **Platforms and languages** says. Then run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

If the exit code is not 0, show the output and offer to realign the repository first, following **When the check is not green**. Commit that work as in step 7, with the message `fix(<platform key>): realign with the spec`, then come back to step 2 for what the user asked. Start a new feature on a repository that is not aligned only if the user chooses to. When the matrix is green, run the check of **The look of the screens** too, and offer the same when a look is not approved. When there are no references, tell the user nothing about them.

### 2. Functional dialogue

When only the brand changes, agree on the new token values and go to step 3; no scenario is needed.

When only the look of a screen changes, agree on the words of `spec/ui/<screen>.md`, or on the picture the user gives, and go to step 3; a new scenario is needed only when no scenario brings the app to the state the reference shows. A screen that differs from a look already approved is a bug: continue with `/multipla:fix`.

**A draft handed over by `/multipla:port`.** A file in `port/drafts/` holds the rules, the screens, the scenarios and the look of a feature the user already decided to have. Start from it instead of asking from the beginning: ask the user its open questions, all in one message and each with the answer you propose, without looking them up again, because the old app does not settle them; leave out what the draft already answers. Write the answers in the draft at once, in the rule, the scenario or the layout they decide and in place of the question, keep the heading with `none` under it, and commit it as `chore: answers on <feature>`: a later session knows only what is written. Then ask what the checks of step 3 find unclear. In step 3 write its rules, screens and scenarios in the spec, give the scenarios their numbers, write each layout of `Look` in `spec/ui/`, adding its words and rows when the file of the screen is already there, and copy its pictures there. The pictures of states built later are in `port/references/`: open them too before you give a color or a size. Its last two parts, `Open questions` and `Entries`, never enter the spec, and nothing in the spec or in the brief of a platform agent names the old app or `port/`. The approval of step 4 is asked as always. When the draft says `Brand: changed`, write the values and copy the files it lists below that line, if any, in `spec/brand/` in step 3, and put that line in every brief of step 5. When the spec already holds scenarios of the draft, the change was interrupted: compare the spec with the draft and write only what is missing. When `spec/` has changes that are not committed, nobody approved them yet: go on from step 4. Otherwise finish it as step 1 says of what an interrupted change left.

Read `spec/product.md` and the existing files in `spec/features/`. Talk about behaviour only: no frameworks, no platform names, and no layouts unless the user asks for a look. Ask one question at a time until you can write:

- **Rules**: the business rules, one per line.
- **Screens**: for each screen its content and its actions. Say what a screen holds and offers, not how it is arranged: each platform arranges it the way its users expect, unless the screen has a reference. Give every element a scenario touches or reads an identifier in backticks, such as `items.add`. Reuse existing identifiers for existing elements.
- **Scenarios**: one per behaviour, each with starting data, steps and expected result.

Write section titles and scenario keywords in the language set by `spec_language`, as the existing feature files do.

### 3. Write the spec

- A new feature goes in `spec/features/F-<nnn>-<slug>.md`, numbered after the highest existing feature.
- A change edits the existing feature file. Change the text of a scenario when its behaviour changes; keep its ID.
- A brand change edits `spec/brand/tokens.json`, or the icons, images and fonts in `spec/brand/assets/`. Besides the four colors the tokens can hold, when the product needs them, more named colors with their `light` and `dark` values, and these groups, in logical units: `"text": {"title": {"size": 28, "weight": 700}}`, `"spacing": {"screen": 16}`, `"corners": {"card": 12}`. When it changes what screens with references show, follow **Setting a picture aside** for the references that show it, as **References** says.
- A screen gets a visual reference only when the user wants its look decided, for example because they give a picture of it. See **References** below.
- A new scenario takes the next free ID. IDs are never reused, including IDs of scenarios deleted in the past. Find the highest ID ever used with:

  ```bash
  git log -p --all -- spec/features | grep -oE "SC-[0-9]{3}" | sort -u | tail -n 1
  ```

- Scenario headings have the form `### SC-<nnn> <title>`.
- A scenario that exists on some platforms only (for example a system gesture the others do not have) carries the line `- Platforms: <platform key>, <platform key>`, with the keys of the platforms it applies to (`- Piattaforme: ...` in an Italian spec; in any other language keep the word `Platforms`). Use it only then.

**References.** `spec/ui/<screen>.md` says in words how the screen is arranged: the order of its elements, what stands out, what scrolls and what stays in place. A screen with references has one table below the words, whose last column and the word `all` stay in English in every language:

```markdown
| Reference | Platforms | Device | Source |
|---|---|---|---|
| `cart.full.light` | all | 393 x 852 | captured |
```

- The name is `<screen>.<state>.<light or dark>`; the screen is the name of the file. `Platforms` is `all` or a list of platform keys. `Device` is the logical size of the device in the picture.
- `captured`: a picture shows the look. It is `spec/ui/<screen>/<state>.<mode>.png`, or `<state>.<mode>.<platform key>.png` when a platform has one of its own. A picture is a PNG. `reconstructed`: there is no picture and the words decide.
- **The words give every value an agent would otherwise choose.** Each platform has its own agent, and what neither the tokens nor the words say comes out different on each. Open every picture there is of that screen first, also one of a state that is built later. Measure sizes and colors on the pixels of the picture, in the logical units of the device, the light and the dark mode each on its own; do not estimate them. Name each icon by its file in `spec/brand/assets/`, and by its code in a font of icons.
- The scenario that brings the app to that state carries the line `- Reference: cart.full.light` (`- Riferimento: ...` in an Italian spec; in any other language keep the word `Reference`). Two scenarios are needed for the light and the dark mode of one state.
- **When a change alters the look of a screen that has references**, change the words first. Then, for every reference it touches, follow **A new picture** when the user gives one, and **Setting a picture aside** when not. Put the scenarios that name those references under `Changed` in the briefs.
- A brand change needs **Setting a picture aside** for every reference with a picture, shared or of one platform, that shows a changed token or asset. Where the layout states the old value, correct it; what else the words need is in that procedure. `Changed` can stay `none` there: `Brand: changed` already renews the captures.

Check every scenario before showing it:

- It starts from a clean app and states its starting data.
- It names elements only through backticked identifiers.
- It says what the user does, and to which element, in words that hold on every platform: "choose", "enter", "open". It does not say "tap", "click" or "swipe": a gesture belongs to one kind of device, and the product may reach another kind later.
- It uses concrete test data ("Milk"), not descriptions ("a product").
- It verifies one behaviour.
- Where a text follows the date, the language or the region of the device, a rule says so, and the scenario states the day and the language it starts from.
- Where a control can be out of use, the spec says when, and how that looks.
- Where only a part of a row or of a block answers, the spec says which.
- Every rule is covered by at least one scenario.

Then check that the spec can be read:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

Exit code 1 is expected here, because the new scenarios have no tests yet, and so is `outdated` on a scenario whose text changed; 0 is fine when only the brand changed, or the rules and the screens. Exit code 2 means the spec text must be corrected, for example a malformed heading or a duplicate ID: correct it and run the check again before asking for approval.

When the change touched `spec/ui/`, check the references too:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .
```

Exit code 1 is expected here. Correct what exit code 2 names before showing the spec.

### 4. Approval

Show the user the diff of `spec/` and ask for explicit approval. With the diff, list in plain words every rule, text and default that you decided and the user did not say. This is the only confirmation that is always required. After the yes, put the work on its branch as **Working branch** says, then:

```bash
git add spec
git commit -m "spec: F-<nnn> <title>"
```

When only the brand changed, use the message `spec: brand <summary>`.

### 5. Dispatch the platform agents

When a scenario of the brief names a reference, a platform without a pack whose contract has no `captures` gets the field first, as step 1 of **The look of the screens** says.

Start one agent per active platform, all in the same message so they run in parallel. The platform list names the agent of each platform. Give each this brief and nothing else:

```
Repository: <absolute path>
Platform: <platform key>
Skills: <the skills the platform list gives for this platform, or "none">
Implement: <new scenario IDs that apply to this platform, or "none">
Changed: <IDs whose text changed, or whose test fails or cannot run, or "none">
Removed: <IDs deleted from the spec or that no longer apply to this platform, or names of tests without a scenario, or "none">
Brand: changed
Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json, spec/ui/<screen>.md
```

Name `spec/ui/<screen>.md` under `Read` for every screen whose references the scenarios or the `Look` lines of the brief name, and leave it out when there is none.

Include the `Brand: changed` line only when this change edited `spec/brand/` or the draft of a port says `Brand: changed`, and then dispatch every active platform, even when its three lists are all `none`. For a brand-only change, leave the feature file out of `Read`. Without that line, leave out a platform when all three lists would be `none` for it and it has no `Look` line.

When the change restricts an existing scenario to some platforms with a `Platforms:` line, put its ID under `Removed` in the brief of every platform it no longer applies to, so that agent deletes its test.

### 6. Handle the reports

Wait until every dispatched agent has reported. Never have two agents working on the same platform.

**Record what passed.** Do this for every platform that reported, before the spec changes again. It says that the tests of these scenarios were checked against the text the spec has now:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" . --confirm <platform key> <scenario ID> <scenario ID>
```

Give it the scenarios of the brief that the report lists as `pass`, and leave out a platform that has none. Never record a scenario its agent did not report as `pass`. The command also prints the matrix; an exit code of 1 is normal while reports are still open.

Collect all questions, settle them in the spec, then dispatch again. While `port/drafts/` holds a file, look up each spec question and each `choice:` in the old app before you ask the user, as `${CLAUDE_PLUGIN_ROOT}/skills/port/ask-the-old-app.md` says.

- **Spec questions.** Put each question to the user, write the answer into the spec, commit it as `spec: clarify SC-<nnn>`, and dispatch again every platform that scenario applies to, with the ID under `Changed`. Do this even for platforms that did not ask: they may have guessed differently.
- **Stopped.** Show the user the scenario, what the agent tried and the failure. Decide together: clarify the spec and dispatch again with the ID under `Changed`; or take the scenario out of the spec for now, commit that as `spec: postpone SC-<nnn>`, and dispatch every platform it applied to with the ID under `Removed`; or stop here, leaving the work uncommitted and the matrix red. If the scenario existed before this change, do not take it out: restore its previous text instead, commit that as `spec: restore SC-<nnn>`, and dispatch with the ID under `Changed`.
- **Toolchain failure** (a `toolchain:` line under `Stopped`). Show the user the failure and wait until it is resolved, then dispatch that platform again with the same brief.
- **Choice note** (a `choice:` line under `Notes`). The agent decided something the user can notice and the spec does not state. It is a spec question that was answered without the user: put it to them and settle it in the spec as a spec question, also when the user keeps what the agent chose, because another platform would choose differently. Leave out what only one platform can have, such as how it answers a key it does not know. When the user says a point may differ between platforms, leave the spec as it is.
- **Skill note** (a `skill:` line under `Notes`). A skill the owner chose could not be used on this machine, and the agent worked without it. Tell the user which one, and ask whether to go on as it is, or to install it and dispatch that platform again with the same IDs under `Changed`.
- **Contract note** (a `contract:` line under `Notes`, from a platform without a pack). The agent could not keep a value of its contract and built with the one it reports. Write that value in `multipla.json` yourself, show the user the change and commit it as `chore: contract of <platform key>`.
- **All done.** Go to the next step.

### 7. Check and commit

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

If the exit code is not 0, follow **When the check is not green**. When it is 0, do what **The look of the screens** says until that check exits with 0 too. Then commit each active platform separately, with the first command once per platform, then the report. Skip a commit whose folder has no changes:

```bash
git add <platform key> && git commit -m "feat(<platform key>): F-<nnn> <title>"
git add trace && git commit -m "chore: update traceability report"
```

When only the brand changed, use `feat(<platform key>): brand <summary>` for the platforms.

### 8. Summary

Tell the user: the scenarios added or changed, the brand change if there was one, the final matrix, the looks they approved, the spec questions that came up and how they were settled, and anything that needed a manual decision. When this change brought the icon of the app, ask the user to look at the icon of the app on each device: no capture shows it. Name the branch the work is on and say that merging it is theirs to do.
