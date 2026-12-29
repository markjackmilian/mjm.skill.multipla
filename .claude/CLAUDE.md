# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this project is

A Claude Code plugin that guides a person through **creating and maintaining one product as several native apps**, starting only from a functional spec.

Cross-platform frameworks share code, and pay for it with an abstraction layer over the native APIs. This project shares the **spec** instead. One agent per platform writes idiomatic native code, and acceptance scenarios with stable IDs keep the platforms aligned.

The goal is a skill people can use on a real product, not a sketch of an idea. It has to cover the whole life of the product:

| Phase | Skill | What it does |
|---|---|---|
| Creation | `init` | Asks the two languages, finds out what the product is, proposes the platforms that fit, checks the toolchains, scaffolds the spec and one native project per platform, proves the chain with one green scenario |
| Evolution | `feature` | Turns a request into rules, screens and scenarios in the spec, gets approval, dispatches the platform agents, closes on a green matrix and, where the app has references, every look approved |
| Maintenance | `fix` | Classifies a bug against the spec, writes the regression scenario, fixes every affected platform |
| Creation, from an app that exists | `port` | Has the old app read, has the user decide what to keep, creates the repository through `init` and brings the features over one at a time through `feature` |
| Any time | `status` | Rebuilds the matrix and explains each gap |
| The way in | `go` | Looks at the folder and at the request, picks one of the five and continues with it |

The person using the plugin talks about behaviour, wording and brand. They should never have to write or read platform code to get a change done. Judge every change to this repository against that.

There is no product type and no closed list of platforms. A product has the set of platforms its owner chose at init, from one family or from several, and every platform keeps one **contract**: a folder named after its key, a `run-tests.sh`, one UI test per scenario with the ID in its name, the outcomes in a format the matrix reads, a log, and a `CLAUDE.md` with its conventions. A platform reaches the contract in one of two ways:

- **A pack**: the plugin ships its template, its setup guide and its agent, and `scripts/platforms.py` holds its contract. iOS (Swift, SwiftUI) and Android (Kotlin, Jetpack Compose) have one. Packs are the verticals, added one at a time as they are proven.
- **Without a pack**: the platform writes its contract in `multipla.json`, and the general agent `multipla:platform` generates the project during init and maintains it afterwards. This is how someone uses a platform, or a way of building one, that has no vertical yet, and still gets the whole infrastructure. An entry with a `contract` never uses a pack, even when its key has one.

Nothing may assume there are only two platforms, only mobile ones, or only packs. No skill names a platform, and `feature`, `fix` and `status` treat both kinds the same; tests check it.

**The plugin fixes what keeps the platforms aligned, not how the code gets written.** It is meant for the public: it must not bind its users to one set of tools or one way of working, and it must work with nothing else installed. Each agent has a work cycle of its own, which is the floor. On top of it the owner of an app may name skills of their own in `multipla.json` (`agent_skills`, for every agent or inside one platform's entry); the skills put them in the brief under `Skills`, and the agent invokes them with the Skill tool. A skill shapes how an agent works inside its folder and never the boundaries, the spec, what done means or who commits. No skill or agent of this plugin may name somebody else's skill as required; a test checks that none is named at all.

An app repository has two languages in `multipla.json`. `conversation_language` is the one the skills talk to the user in; `spec_language` is the one the files of `spec/` are written in, and the matrix labels follow it. They can differ.

Until `multipla.json` is written, `init` keeps the user's answers in `multipla-init.md` in the app repository, so that an interrupted run resumes instead of asking again. It is never committed, and `init` removes it at the end.

## Names

The repository is `mjm.skill.multipla` and the plugin is `multipla`: the commands are `/multipla:<skill>`, the agents are `multipla:<agent>`, and an app repository is configured by `multipla.json`. The marketplace is `markjackmilian`, so the plugin installs as `multipla@markjackmilian`.

The plugin was first called `multinative`. The design and the plan in `docs/superpowers/` still use that name, and so does any app repository created before the rename, which needs its `multinative.json` renamed to `multipla.json`.

"App repository" means a repository the plugin generates and maintains. "This repository" is the plugin.

## Invariants

Every skill, agent and template exists to uphold these. A change that weakens one needs the maintainer's explicit yes.

1. **Spec first.** No production code changes without a scenario, a visual reference or a brand token that asks for it.
2. **Isolated agents.** A platform agent reads `multipla.json`, `spec/` and its own folder. It never reads another platform's code.
3. **Ambiguity is settled in the spec.** An agent that finds an unclear point returns the question. The answer is written in the spec, so it holds for every platform.
4. **Done means aligned.** Every scenario has a passing test on every platform it applies to, and every visual reference is approved on every platform it applies to.
5. **Agents never edit the spec** and never weaken a test to make it pass.

## Layout

```
.claude-plugin/   plugin.json and marketplace.json: the repository is its own marketplace
skills/           go: the way in; init, feature, fix, status, port: the orchestration, one SKILL.md each
skills/port/ask-the-old-app.md   how `port` and `feature` look up an open point in the old app
skills/init/platforms/   one setup guide per pack: what init asks, checks and writes for it
skills/init/without-a-pack.md   the same for a platform without a pack, with the rules of the contract
agents/           ios-swift.md, android-kotlin.md: one per pack; platform.md: the general agent; ui-reviewer.md: compares a capture with its reference; reader.md: reads the old app of a port
scripts/          platforms.py (the packs and the contract), traceability.py (scenario by platform matrix), visuals.py (references, captures and approvals), pictures.py (compares two captures), porting.py (the map of a port), old_app.py (reads the folder of an old app), scaffold.py (creates an app repository)
scripts/tests/    unit tests for the scripts, the templates and the text of skills and agents
evals/            the eval suite: one folder per case, and _fixtures/ with the app repository the cases start from and two old apps, which are only read
templates/        spec/<language>/, one folder per pack, and repo/CLAUDE.md, which sends the requests made in an app repository to `go`: what scaffold.py copies
docs/superpowers/ the design and plan of v0.1, in Italian, a record that is not kept in sync; and, in English, the design of the port of an existing app with its two plans, the visual references and the port
```

## Commands

```bash
python3 -m unittest discover -s scripts/tests     # all tests, a few seconds
python3 -m unittest scripts.tests.test_traceability -v     # one module
claude plugin validate . --strict                 # the plugin manifest and the frontmatter
claude plugin eval . --tag smoke --scaffold --allow-tools Bash Write Edit --no-publish     # real sessions, graded; about a minute
claude --plugin-dir "$PWD"                        # try the plugin; run it from an empty folder, then /multipla:init
```

`scripts/traceability.py <app repo>` exits with 0 when the matrix is aligned, 1 when it is not, 2 when the app repository itself is broken. The skills rely on these codes.

A pass counts only while it is fresh. `traceability.py` marks a cell `outdated` when a file of the platform is newer than its results, or when the text of the scenario is not the one its test was checked against. The first pass of a new test records the text by itself; after a change of the text only `--confirm <platform key> <SC-nnn>...` does, and `feature` and `fix` call it for what an agent reported as `pass`. The records are in `trace/confirmed.json` of the app repository and are committed. None of this asks anything new of a platform: the contract is unchanged.

`scripts/visuals.py <app repo>` exits with 0 when every visual reference is approved, or there is none, 1 when one is not, 2 when `spec/ui/` or a record is broken. A reference is a row of the table in `spec/ui/<screen>.md`; a scenario names it with a `- Reference:` line, and its test leaves a capture in the folder the contract calls `captures`, an optional field. `--note` keeps a difference for the review page, `--approve` stores the capture the user accepted in `trace/ui/` with a digest of the picture, the layout and the tokens, and `--supersede` marks a reference whose look is about to change: it renames the shared picture to `<state>.<mode>.superseded.png` and deletes those of single platforms. So a shared picture found beside a superseded reference is a new one, and the script exits with 2 and says what to do. A new picture for every platform goes through `--supersede` first; the procedure is in the shared section on the look of `feature` and `fix`. The script compares only two captures of one platform, never a capture with a picture of another app: the `ui-reviewer` agent finds those differences and the user decides.

`scripts/porting.py <app repo>` exits with 0 when a port is complete or closed, 1 when something is open, 2 when the map or the repository is broken. `port/map.json` holds one entry per thing the old app does, with its evidence, the user's decision and what covers it. Only the script writes it: `--join` takes in what the readers wrote and gives the IDs, `--decide` and `--cover` the rest, and `--close` turns the map into a record that is not checked again. The script and the reader never write in the old app, and `--join` refuses when a file of it changed while it was read. The path of the old app is in `port/.source`, out of git.

`scripts/platforms.py catalog` prints the packs, the kind of machine each builds on and where the guides are, for `init`. `scripts/platforms.py active <app repo>` prints the platforms of a repository with their agent, test command and logs, and its two languages; `feature`, `fix` and `status` start from it, and the `Skills` line of every brief comes from it. It resolves each platform to its pack or to the contract in `multipla.json`, and it is the only place that does.

## Working here

- **Raise `version` in `plugin.json` with every push that changes a skill, an agent, a script or a template.** While it stays the same, whoever installed the plugin gets nothing new.
- **Skills and agents are prose that Claude executes.** Their wording is the behaviour. `scripts/tests/test_plugin_files.py` pins the sentences that matter; when you add a rule to a skill or an agent, add the assertion first.
- `feature` and `fix` share their "not green" section and their section on the look of the screens word for word, and `feature`, `fix` and `status` share their "Platforms and languages" section. Tests check both. Change the copies together.
- **`go` only chooses.** It does none of the work of the skill it picks, and repeats none of its checks. A rule about how a feature or a fix is done goes in that skill, never in `go`.
- **Only the `reader` sees an old app.** No platform agent, brief or file of `spec/` names it or `port/`: what the platforms need goes through the spec. No text of the port lists frameworks, and tests check both. A guide for one framework is added only when a real port shows the need.
- **A reference enters `spec/ui/` with the feature that builds it.** `feature` and `fix` close only when every reference is approved, so one that is there too early blocks them all.
- **No skill names a platform**, its agent or its tools. What is true of one platform only goes in its pack: the catalog entry, the setup guide, the template or the agent.
- **The three platform agents share their `Skills` section and their section on the look word for word**, and all three have `Skill` among their tools: without it an agent cannot invoke a skill. A test checks both.
- **The three platform agents share their work cycle.** A pack changes how a platform is built, never how a scenario is handled; a test pins the sentences that must stay in all three. Change them together.
- **The unit tests only read text.** They cannot tell whether a skill works. The proof is a real run: load the plugin with `--plugin-dir`, create an app, add a feature, fix a bug, and read what the orchestrator and the agents did. That needs Xcode, XcodeGen, an iOS simulator, the Android SDK and an emulator, and each test run takes minutes.
- **The evals run real sessions, one turn each.** A case is a folder in `evals/` with a prompt, its graders and, when it starts from an app repository, a `fixture.sh` that sources `evals/_fixtures/app-repo.sh`. It is tagged `smoke` (which skill a request reaches and what it does first) or `slow` (it starts an agent). Run the smoke cases when you change a description or the first move of a skill, and both when you change an agent. Add a case when a real run shows a behaviour worth keeping. Three things about the runs shape the cases: the `CLAUDE.md` of the run's folder is not loaded, so a case measures the descriptions alone; a `tool_used` grader counts the calls of the session itself, and what an agent did is read from the trace with a `regex` grader; nothing may depend on git, which did not start inside the runs on the Mac the suite was written on. Always pass `--no-publish`: without it the report is uploaded.
- **Scripts** run on Python 3.9 with the standard library only. Skills call them through `${CLAUDE_PLUGIN_ROOT}`, never through a relative path.
- **Templates** use `__NAME__` placeholders; `test_templates.py` holds the list of the known ones. Every spec language has the same files.
- **A new pack** is one catalog entry, one agent file, one template folder with a `run-tests.sh` and a `CLAUDE.md`, one setup guide, the checks of its fields in `scaffold.py`, and a reader in `traceability.py` when its test results come in a new format. `test_platforms.py` fails until all of them are there. If adding one needs to touch a skill, the design has drifted.
- **A pack should grow out of a platform that worked without one.** The `CLAUDE.md` the general agent wrote in a real app, and the contract in that app's `multipla.json`, are the first draft of the template and of the catalog entry.
- **The contract is the interface of the plugin.** A change to it reaches every app repository that has a platform without a pack: treat it like a change to an invariant.
- Everything committed here is in English. The spec of an app repository is written in the language its owner picks in the wizard, and the matrix labels follow it (`en` and `it` exist).
- The maintainer works in Italian: talk to them in Italian.

## Where the work is

A first end-to-end run (a shopping-list app, 22 scenarios, both platforms, through creation, evolution and one fix) closed green without hand-written code. It also showed where the plugin is weak:

- **Agents did not ask.** Where the spec was silent they chose and wrote the choice in their notes. Invariant 3 held only because the orchestrator read the notes.
- **What the spec does not state diverges.** Two platforms shipped different placeholder texts and the matrix stayed green.
- **Same scenario, different checks.** One platform asserted what the user sees, the other only the accessibility value. The matrix proves that a test exists and passes, not that two tests check the same thing.
- **Isolation is an instruction, not a block.** One agent stopped every Gradle daemon on the machine.
- **One small app, one run.** Nothing is known yet about larger products, repeatability, or a person who is not also the author.

Since that run the fixed mobile wizard became the two languages, the discovery, the platform proposal, the contract, the platforms without a pack, the owner's skills for the agents and the `go` skill.

A second run tried them on the smallest case: a command-line app for macOS in Swift, one platform, without a pack, with one skill from another plugin for the agent. The maintainer's assistant played the person, one message at a time. Creation, one feature of nine scenarios and one fix closed green, 11 scenarios, with no hand-written code. What it showed:

- **The proposal followed from the discovery**, and the general agent built a project that kept its contract at the first attempt. The orchestrator's contract needed no correction.
- **`go` is not reached by plain words in an empty folder** when another plugin claims every new idea: that plugin's skill started instead. Inside an app repository the `CLAUDE.md` the scaffold writes was enough, and the session went straight to `feature` and `fix`.
- **init created the files without waiting for a yes.** It now sums up the configuration in plain words and waits.
- **The agent chose again where the spec was silent**, and called it a platform adaptation. It now reports such a thing on a `choice:` line, and `feature` and `fix` settle it in the spec. Whether agents use the line is untried.
- **The brand went stale**: the bootstrap built the theme from the template's tokens, before the user reviewed them. The bootstrap now leaves the brand for the first feature.
- **The agent followed the owner's skill and kept its boundaries**, and said where it departed from the skill: it wrote the nine failing tests in one go.

A third run put a pack beside a platform without one: the same product as an iPhone app and as a command-line app for macOS, one skill of the owner's for both agents, through creation, a feature and a fix. It closed green on both, 17 scenarios. What it showed:

- **The three fixes of the second run held.** init waited for a yes, the bootstrap left the brand alone, and both agents, the pack's too, wrote `choice:` lines.
- **A green matrix hid a divergence, and the `choice:` lines found it.** One platform accepted "+3" as an interval and the other refused it, with every scenario passing on both. The orchestrator compared the choices, asked the user and wrote the answer in the spec as scenarios.
- **Where the spec stated texts and results, the tests were equivalent.** On the scenarios compared by hand both platforms asserted the same data, the same wording and the same outcome.
- **A bug reported on one platform was there on the other too.** The regression test failed on both before the fix.
- **Settling choices costs rounds.** A feature asked as "the minimum" went from 11 to 16 scenarios in three rounds of agents, and each round brought a new choice. The skills now leave out what only one platform can have, and leave the spec alone when the user says a point may differ. `feature` and `fix` still commit the platform code only after the choices are settled, so an interrupted session loses nothing but leaves it uncommitted.
- **A session that ends while an agent is working loses that agent's report.** It happened because the run was driven without a terminal. The orchestrator recovered by running the tests again and reading the code.

An eval suite, in `evals/`, now repeats part of this on every change: eight cases at first and fifteen now, one turn each, on a fixture with one command-line platform. The ninth has the reviewer of the looks compare two drawn pictures; the tenth asks in plain words for a screen to look like a picture; the last five are on the port, two of them with the reader on invented old apps. The first runs of the eight, three per case on Sonnet, showed:

- **Plain words reached the right skill on the descriptions alone**, 15 runs out of 15: a new behaviour, a bug, a question on the state, a new app in an empty folder, an interrupted creation. A request that had nothing to do with the plugin started none of its skills. "How are things?" alone did not reach `status`; a question that names the app or the spec did.
- **Without the plugin the same bug report changed the app code**, 3 runs out of 3. With it, every run compared the report with the spec first and left the next move to the user.
- **An interrupted creation resumed from its notes**, in their language, and waited for a yes.
- **An unclear scenario came back as a spec question**, 3 runs out of 3, with no test and no code written.
- **Where the spec was silent the agent wrote a `choice:` line every time, and the choices differed**: asked to remove a plant, one run refused an unknown name with an error and two ignored it. That is the divergence between platforms, seen between runs of one agent.
- **The agent did not read the other platform's folder or edit the spec**, as far as its tool calls show; what a shell command read is not checked.

The suite does not cover what happens after the user's answer, a whole feature from the approval to the commit, or the packs. On 0.3.0 before its final review, the nine cases ran three times each and 26 runs of 27 passed; the one that failed was a correct report the grading model marked wrong. On 0.4.0 the fifteen ran twice each and all passed.

A fourth run, on the fixture of the evals with Sonnet and the maintainer's assistant playing the person, tried what 0.2.1 added: a feature that rewords an existing scenario, a fix started over an uncommitted edit, and a session that closed right after the spec was committed. All three closed green and committed, on one command-line platform. What it showed:

- **The orchestrator recorded what passed each time**, with `--confirm`, before it committed.
- **The uncommitted edit was noticed and stayed out of the commits.** The session showed it and waited.
- **The interrupted change was found.** The matrix gave the reworded scenario as `outdated`, and `feature` finished it from there. Before 0.2.1 it would have been green.
- **One session out of four answered "where do we stand?" without the skills**, by reading the files, and offered to write the platform code itself. When told to go ahead it read the `CLAUDE.md` again and went through `go`.
- **A fix for a spec gap added the scenario and not the rule**, so the Rules of the feature said nothing of what was decided. Since 0.2.2 `fix` asks for both, and the rule was there in all four spec gaps tried on the same fixture.
- **A rule can say more than its scenario.** In the first of those trials the user widened the rule while approving it, no scenario covered the addition, and the matrix was green. `fix` now asks for a scenario for that too; the same case, run twice more, got one both times.

A fifth run tried the visual references of 0.3.0 on the two packs: one booking screen of an existing cross-platform app, built from two pictures of it, light and dark, as an iPhone and an Android app. Sonnet ran the sessions; the maintainer's assistant played the person, and the maintainer looked at the screens as they came and at the running apps. Creation, one feature, one change of the look and one bug of the look closed with 17 scenarios green on both, four pairs approved and no hand-written code. What it showed:

- **The first captures were already close.** Four reviewers listed 21 differences, all real, and missed one a person saw at once: a number was too thin. It took two rounds on iOS and three on Android to satisfy them.
- **Picture and words disagreed on three measures.** All the reviewers noticed at least one, none chose, and the orchestrator asked.
- **What the captures leave out, nobody checks.** On Android the status bar could not be read, and only a person with the running app saw it. The agents now look at it on the device.
- **The session went on correcting after the person had looked.** They had named three things; it also chased differences the reviewers were unsure of, and made worse something just accepted. Now only what the person named is open, and an uncertain difference is a note, not a defect.
- **A fix that was not needed broke the launch.** Asked to check a status bar that was readable on iOS, the agent replaced the SwiftUI start of the app, which then crashed at every launch. It found out after a whole test run and kept a UIKit start. The agents now launch the app once before the suite when they touch how it starts, and the iOS one never replaces the SwiftUI `App`.
- **An agent deleted the test of the launch scenario**, because its screen had replaced the placeholder. The matrix showed it. The agents now delete only what `Removed` names.
- **A button moved in plain words, in a new session, went as designed**: words first, the old pictures set aside, the session's two choices named, a yes before any code. With no picture to follow, the reviewer found from the words alone that on Android one distance was not the one they gave.
- **A color changed by hand on one platform was fixed there only**, without a scenario, and the look was approved again by itself, because the capture was the approved one once more.
- **Some of these corrections were tried again.** They were in force for the last two cases, the button and the color, in new sessions: the session touched only what was asked, reviewers put their doubts under `Unclear`, and one defect took one round.

A sixth run ported an existing app with 0.4.0 before its release: a small public sample made with a cross-platform framework, rebuilt with both packs from pictures of its iPhone version. Sonnet ran the sessions, the maintainer's assistant typed the messages, the maintainer looked at the screens and decided. Four features closed green: 106 entries (54 kept, 33 changed, 19 dropped), 122 scenarios, 18 looks on each platform, no hand-written code, a day and 58 dollars at API prices. The result is the repository `multipla-example-port`. What it showed:

- **It resumed.** A new session told only "let's go on" found the feature that was interrupted, gave the agents only what was missing.
- **A green matrix and twelve reviews without a defect hid an app that could not be swiped back.** The iOS agent had stacked its screens by hand. Nothing in the spec or in a capture speaks of the gestures of the system: the agents now use the platform's navigation and try the way back on the running app.
- **What no words name does not exist.** The icons the user had kept were in `spec/brand/assets/` and both agents used those of the system. With the glyphs named and the values measured in the words, the first captures were close: six rounds for the first feature, three for the second, one for the third.
- **Numbers taken from the code or from a reviewer were often wrong**: the space around a thing counted as its size, a color estimated by eye. The words of a look are now measured on the pictures.
- **An answer that lived in the conversation was asked again** by the next session. Answers now go in the draft.
- **A decision stood on a reading the study had corrected**, and nobody said so. It is now asked again.
- **The same date in two languages, with every scenario green**: the test computed its text as the app did. Expected texts are now written by hand, and what follows the device is stated.
- **The inventory misses what no single line says.** Of 142 behaviours listed by hand it had 89 in full, 23 in part, 29 not at all and one wrong: effects on other screens, unsaved changes, absences, failures. The study of a feature added little there. The reader now looks for these kinds on purpose; the measure was not taken again.
- **The time went in the test suites**, up to 47 minutes for one platform, whole at every correction. `run-tests.sh` of the packs now takes scenario IDs.

Still unknown:

- **A platform with a real window, without a pack.** Every platform without a pack so far used a terminal. On macOS a windowed interface test needs Automation Mode, which only the owner of the machine can turn on.
- **Two platforms without a pack.**
- **Whether the corrections of the sixth run hold.** None has been through another port.
- **The port of a larger app**, of one made with another framework, or with a platform the old app never ran on.
- **Visual references beyond one device size**, and on a platform without a pack.
- **The rules on the launch of the app, on the SwiftUI start and on deleted tests** have not met a real case since they were written.
- **A person who is not the author.** No run had one: the maintainer's assistant has played the person since the second.
- The orchestrator decides the contract of a platform without a pack from what it knows. A wrong pattern in `test_name` shows up as tests without a scenario or as scenarios that stay `missing`, not as an error.

The README lists the other limits.
