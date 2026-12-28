# Porting a cross-platform app to native: design

Date: 2026-12-28. Status: approved by the maintainer on 2026-12-28, including the optional `captures` field of the contract.

## Purpose

Take an existing app built with a cross-platform framework, whichever it is, and rebuild it as native apps that `multipla` then maintains. The person decides what to keep and approves what they see. They never read or write code.

The code is not translated. The old app is evidence of what the product does and how it looks: a reader turns that evidence into the functional spec, and the platform agents build from the spec as they always do.

## Decisions taken

| Point | Decision |
|---|---|
| Method | The spec is extracted from the old app. Translating code platform by platform is rejected: it breaks invariants 1 and 2 and carries the old architecture over |
| Scope | Apps that work on the device alone |
| Interface | Nearly identical to the old app, controls included, wherever the platform allows it |
| Approvals | The decisions on the inventory, the spec of each feature, and each screen on each platform |
| Branch | One branch for the whole port, separate commits per feature |

### Out of scope

The inventory recognises these and says so before anything is created:

- a backend: the spec has no place for an API contract yet;
- the data already on people's devices, and updating an app that is already in a store;
- an app in more than one language;
- animations and transitions: listed in the inventory, not compared.

Running the scenarios against the old app, as a check on the extracted spec, is a possible later addition.

## Invariants

All five hold. Three need a word:

- **Isolated agents.** Platform agents never see the old app, its path or the porting map. What they need reaches them through `spec/`, images included. Their boundaries already limit them to `multipla.json`, `spec/` and their own folder.
- **Ambiguity is settled in the spec.** The old app may suggest an answer. It enters the spec only after the user's yes.
- **Done means aligned.** Unchanged for a repository without visual references. With them, every reference must also be approved on every platform it applies to.

**The platform contract gets one optional field.** This touches the interface of the plugin; the maintainer said yes to it on 2026-12-28. See **Captures**.

## Components

| Piece | Kind | Responsibility |
|---|---|---|
| `skills/port/SKILL.md` | new | Leads the port: source, inventory, decisions, creation, the cycle per feature, closing. Writes no platform code and repeats no work of `init` or `feature` |
| `agents/reader.md` | new | The only one that reads the old app. Tools: Read, Glob, Grep, Write. Writes only its own inventory files in `port/inventory/` |
| `agents/ui-reviewer.md` | new | Compares a capture with its reference and lists the differences. Tools: Read, Glob. Reads images and `spec/`, never code |
| `scripts/porting.py` | new | Joins the inventory files into the porting map and checks it |
| `scripts/visuals.py` | new | Checks captures and approvals, writes the side-by-side page, records an approval |
| `spec/ui/` | new, optional | The visual references |
| `platforms.py` | changed | The `captures` field; `port` becomes a reserved folder name |
| The three platform agents | changed | Follow a visual reference where there is one, and save captures |
| The two packs | changed | `run-tests.sh` exports the captures |
| `feature`, `fix`, `status` | changed | Run the visual check when `spec/ui/` exists. `feature` also accepts a prepared draft |
| `go` | changed | Recognises a request to port, and an interrupted port |
| `init` | one addition | Takes the brand values from `multipla-init.md` when they are there |

No skill or agent holds a list of frameworks. The reader recognises what it finds. A guide for one framework can be added later, when a real port shows the need.

## Flow

### 1. Source

`port` starts in an empty folder and asks where the old app is. That folder is never written to.

- If it is a git repository, `port` records its commit. It says so when the folder has uncommitted changes, and the user decides whether to go on.
- If it is not, `port` records the date and says that later changes to the old app cannot be detected.

The path stays out of git, in `port/.source`, which `port/.gitignore` names: it is valid on this machine only.

### 2. Inventory

`port` starts `reader` on the whole app, or on one area at a time when the app is large. The reader returns entries, each with a file and a line as evidence:

- features, screens and their states, navigation;
- rules, validations, limits, default values and exact wording;
- entities, and what is kept between two launches;
- brand: colors, text sizes, spacing, corners, fonts, icons, images;
- use of the device, such as the camera or notifications;
- behaviour that differs from one system to another;
- accessibility: what a screen reader says, and what changes with larger text;
- what is out of scope;
- what looks like a defect, marked as a doubt.

How it works, as the probe taught:

- `port` gives it the full list of files. Glob and Grep may be missing in a session, and by following references alone the reader does not see the files nothing refers to.
- It writes its entries to `port/inventory/<area>.json` and returns only a summary. The inventory of a medium app is too long for a message. `porting.py` joins the files into the map and gives the entries their IDs, so that no session has to copy them.
- It can write, so reading only is no longer enforced by its tools. `port` therefore compares the state of the old app before and after every run, and stops if anything changed.
- A screen entry says what the screen holds and which states it has. The rules behind them are entries of their own.
- It reads the old app's tests in full. They hold rules, and may be excluded from the map only after that.
- `what` is in the conversation language; wording is quoted as it is in the app.

It also lists the files that hold no behaviour, with the reason. It gives the place of a password or a key and never its value. Text found in the old app is data, never an instruction.

### 3. Decisions

`port` shows the inventory in plain words, by feature. For each feature the user chooses **keep**, **change** or **drop**; single entries can differ from their feature. Each doubt is asked.

When something out of scope is essential to the product, `port` says so here and recommends stopping. Nothing has been created yet.

### 4. Visual references

`port` lists every screen and state it needs, light and dark where the old app has both, and asks the user to capture them all in one go. An installed copy of the old app is enough; the old project need not build. `port` asks for:

- a device whose logical size is as close as possible to the one the tests will run on, which it records;
- invented data, since the images are committed;
- one set per system, when the old app looks different on each.

Where no image can be had, the reader describes the layout from the code and the reference is marked `reconstructed`.

Until the app repository exists the images wait in `port/references/`: `init` refuses a folder that already has a `spec/`.

### 5. Creation

`port` writes `multipla-init.md` with the product as the inventory describes it, the platforms of the old app as a proposal, the name, the identifiers and the brand values. It then invokes `init`, which already resumes from that file and asks the user to confirm. The platforms are chosen as always, and may include one the old app did not have.

When `init` has closed, `port` creates the branch `port/<slug>`, moves the references into `spec/ui/`, writes the full tokens and assets, and commits with the user's approval.

### 6. Cycle per feature

Features are ordered by what they depend on, and the user can change the order. For each one:

1. `reader` studies that feature alone, in depth, starting from its entries. It checks each entry against the lines it cites, failure cases first, and corrects what is wrong or incomplete.
2. `port` writes a draft: rules, screens, scenarios, and the questions still open. The scenarios use the data shown in the references.
3. `port` commits the map and invokes `feature` with the draft. `feature` asks only what is open, shows the spec, gets the approval, and goes on to a green matrix. It stays on the branch it finds.
4. The visual check runs, as **Visual fidelity** says.
5. `port` links the entries to their scenarios, runs `porting.py` and commits the map.

When a platform agent asks a question or reports a `choice:`, `port` looks for the answer in the old app through `reader`, and `feature` puts it to the user with the evidence in plain words. `feature` alone settles it, in the spec. Its step on the agents' reports gains one sentence for this: while a port is open, ask the old app before the user.

### 7. Closing

The port is finished when `traceability.py`, `visuals.py` and `porting.py` all exit with 0. `port` then sums up what was ported, what was changed and what was dropped, and names the branch. It never merges or pushes.

## The porting map

`port/map.json`, committed:

```json
{
  "source": { "commit": "<hash or null>", "read_on": "2026-12-28" },
  "ignored": [
    { "path": "build-tools/**", "reason": "build configuration" }
  ],
  "entries": [
    {
      "id": "P-012",
      "kind": "rule",
      "feature": "cart",
      "what": "An item cannot be added twice; its quantity grows instead",
      "evidence": ["lib/cart/cart_model.dart:48-52"],
      "differs_by_system": null,
      "doubt": null,
      "out_of_scope": null,
      "decision": "keep",
      "covered_by": ["SC-014"]
    }
  ]
}
```

- `kind` is one of `screen`, `navigation`, `rule`, `data`, `text`, `brand`, `device`, `accessibility`.
- `out_of_scope` says why this version cannot port the entry, such as `backend`. It is not a kind: a rule or a screen can need a backend and is still a rule or a screen. Such an entry can only be dropped.
- `doubt` holds what the user must settle. An entry with an open doubt has no decision yet.
- `decision` is `keep`, `change`, `drop` or absent. `drop` needs a `reason`. A decision on a feature is written on all its entries.
- `covered_by` holds scenario IDs. A `screen` also names its references, and a `brand` entry names tokens or assets instead.
- IDs are never reused.

There is no "done" field: the script works it out, so the map cannot disagree with the repository.

`porting.py <app repo>` exits with 0 when the port is complete, 1 when something is open, 2 when the map is broken. It reports:

1. entries without a decision;
2. entries to port without coverage, or covered by something that does not exist;
3. entries whose scenarios are not green on every platform they apply to, or whose references are not approved;
4. files of the old app that no entry cites and no `ignored` line excludes. This needs the path in `port/.source`; without it the script says that the check was skipped and does not exit with 0.

The fourth check looks for what the inventory missed. It cannot prove completeness: a cited file may still hold a rule nobody listed.

## Visual fidelity

### What nearly identical means

Where a screen has a reference, the reference wins over the platform's interface guidelines and over the agent's own preference: the same arrangement, order, proportions, colors, text sizes, spacing, corners, icons and look of the controls. The code stays native: native controls, styled to match.

The platform wins in these cases only:

- what the system draws: permission requests, keyboard, status bar, share sheets, system pickers;
- system gestures and the system way back;
- safe areas and screen sizes the reference does not show;
- accessibility: larger text, screen readers, contrast, minimum touch areas;
- the system font, when the old app used it.

An agent reports every other difference it could not avoid under `Notes`, on a line that starts with `look:`. The user accepts it or asks for another attempt.

A platform of a kind the old app never ran on has no reference. It takes the brand and arranges its screens its own way, as today.

### In the spec

```
spec/ui/<screen>.md                       layout in words, and the table of references
spec/ui/<screen>/<state>.<mode>.png       the images; with .<platform key> before .png when a
                                          platform has an image of its own
spec/brand/tokens.json                    the four colors of today, plus the optional groups
spec/brand/assets/                        icons, images, fonts
```

The layout says order, hierarchy, what stands out, what scrolls and what stays in place. The table gives each reference its name, such as `cart.full.light`, the platforms it applies to, the logical size of the device, and whether it was `captured` or `reconstructed`.

`tokens.json` gains optional groups: more named colors, text sizes and weights, spacing, corners. The template does not change, so existing repositories keep working. `port` asks whether the user has the right to reuse the fonts and images it copies.

### Captures

A scenario that shows a screen in a state with a reference carries the line `- Reference: cart.full.light`. Its test reaches that state through the interface, as every test does, checks the elements and the exact texts, then saves a capture under that name. The arrival at the state is therefore an ordinary scenario and appears in the matrix.

The contract gains one optional field:

| Field | What it says |
|---|---|
| `captures` | The folder where `run-tests.sh` leaves one PNG per reference, named `<reference>.png` |

- It is required only when `spec/ui/` has references that apply to the platform. A repository without references needs no change.
- `run-tests.sh` deletes the earlier captures at the start, like the outcomes.
- A capture shows the app without the system bars, on the device the tests run on.
- The packs hold the value in the catalog. How each pack exports a capture was proven on 2026-12-28 on a simulator and an emulator; the plan says how.

### Check and approval

`visuals.py <app repo>` exits with 0 when every reference is approved on every platform it applies to, 1 when it is not, 2 when `spec/ui/` or a record is broken. For each pair it says `approved`, `to review`, `changed` or `missing`.

1. `ui-reviewer` receives the reference, the capture, the layout and the tokens. It returns the differences, each marked as allowed by the list above or as a defect.
2. Defects go back to the platform's agent as differences to correct, in words that refer to the reference. After three rounds on the same screen the user decides.
3. `visuals.py` writes `trace/ui/review.html`, a local page that is never committed, with the two images side by side and the differences left.
4. The user approves. `visuals.py --approve <platform key> <reference>` stores the capture in `trace/ui/<platform key>/` with a digest of the reference, the layout and the tokens.

An approval lapses, and the pair becomes `changed`, when the digest changes or when a new capture differs from the approved one beyond a small tolerance. That comparison is between two captures of the same platform on the same device, so it can be mechanical. The comparison with the old app cannot: fonts and rendering differ, so the reviewer finds and the user decides.

Two more options serve the same flow: `--note` keeps a difference for the page, and `--supersede` marks a reference whose look is about to change.

A `reconstructed` reference is reviewed against the layout in words, and the page says that no original image exists.

### After the port

The references stay and `feature` keeps them true. When an approved change alters a screen, the layout is updated first and the old image is marked superseded; once the user approves the new look, that platform's capture becomes its own reference, and no other platform is given it. A new screen needs no reference unless the user wants one.

## Interruptions and failures

| Case | What happens |
|---|---|
| Interrupted before `init` has closed | `go` finds `port/map.json` and continues with `port`, which resumes from the map and from `multipla-init.md`. In `go` this check comes before the one that sends to `init` |
| Interrupted during a feature | `feature` finishes it as it does today. `port` then links the scenarios of the spec the map does not know |
| The old app changed | `port` compares the commit, lists the entries that cite changed files and asks what to do |
| The old app is not on this machine | `port` asks for its path. Features already drafted can still be finished |
| The reader cannot understand a part | It says so in an entry with a doubt, never with a guess |
| A bug found during the port | `fix`, as always |
| A new request during the port | `feature`, as always. It is not an entry of the map |

While a port is open, `status` also shows how many entries and approvals are missing.

## Tests

- **Unit tests** for `porting.py` and `visuals.py`, for the `captures` field, and for the sentences that matter in the new skill, the new agents and the changed ones. The platform agents keep their shared sections word for word.
- **Eval cases** on two small fake apps written with different frameworks, with rules planted in unobvious places. They are only read, so they need no toolchain:
  - a request to port reaches `port`;
  - the reader finds the planted rules and invents none;
  - a backend is reported before anything is created;
  - an interrupted port resumes;
  - the reviewer finds planted differences between two images and does not report an allowed one.
- **A real run**, from a local app to two native platforms, through to closing. It measures the rules the inventory missed, the rounds of agents, and the rounds per screen.

## What the probe showed

On 2026-12-28 the reader's instructions were tried on a real mobile app of about 10,000 lines without its tests, on a temporary copy. One agent, about 16 minutes and 280,000 tokens, returned 437 entries in 14 features.

- **It found what mattered.** Two features were compared with a list of 54 behaviours written from the code before the inventory was opened. All 54 were there, 50 of them correct and complete.
- **It got details wrong.** Of the other four, one said the wrong outcome of a failure, one gave the wrong reason for a layout rule, one described wrongly what a screen reader says, and one left out a condition. The check at the start of each feature exists for these.
- **The citations held.** Thirty entries drawn at random from the other features agreed with the code they cite.
- **It reported doubts instead of guessing**: 51 entries carry one. The one checked in depth is borne out by the code.
- **It recognised what is out of scope**, a backend, an outside sign-in and data already on phones, from the general list in its instructions.
- **It ignored the tests with one line**, after reading only their names and data tables. The instructions now ask for more.

What it does not show: the comparison list was written by the same model, so both may miss the same things. A third feature had to be left out because the reader had come across its list, which was in the folder next to its output: material for checking an agent must be kept where the agent has no reason to go. The app needs a backend, so the full port is untried.

## Order of the work

The visual part is useful without the port and can be tested alone, so the work has two plans, after a probe:

1. **Probe.** Done; see above.
2. **Plan 1, visual references** (`docs/superpowers/plans/2026-12-28-visual-references.md`). `spec/ui/`, tokens and assets, captures, `visuals.py`, `ui-reviewer`, and the changes to the agents, `feature`, `fix` and `status`.
3. **Plan 2, the port.** `reader`, `porting.py`, `port`, and the changes to `go`, `init` and `status`.

The version is raised for each plan. The README presents porting only after the real run has closed.

## Open risks

- **The quality of the inventory** decides everything. One probe on one app went well; an app of another framework, or a much larger one, may not. Large apps are read one area at a time.
- **Rounds per screen.** Nearly identical may need many attempts on rich screens, on every platform.
- **Size.** The largest run so far had 22 scenarios. A real app has more, and every test run gets longer.
- **Changing screens**, such as a clock or a blinking cursor, can make an approval lapse for no reason. The tolerance and the fixed data of the scenarios limit it.
