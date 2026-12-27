# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this project is

A Claude Code plugin that guides a person through **creating and maintaining one product as several native apps**, starting only from a functional spec.

Cross-platform frameworks share code, and pay for it with an abstraction layer over the native APIs. This project shares the **spec** instead. One agent per platform writes idiomatic native code, and acceptance scenarios with stable IDs keep the platforms aligned.

The goal is a skill people can use on a real product, not a sketch of an idea. It has to cover the whole life of the product:

| Phase | Skill | What it does |
|---|---|---|
| Creation | `init` | Asks the product type and the platforms, checks the toolchains, scaffolds the spec and one native project per platform, proves the chain with one green scenario |
| Evolution | `feature` | Turns a request into rules, screens and scenarios in the spec, gets approval, dispatches the platform agents, closes on a green matrix |
| Maintenance | `fix` | Classifies a bug against the spec, writes the regression scenario, fixes every affected platform |
| Any time | `status` | Rebuilds the matrix and explains each gap |

The person using the plugin talks about behaviour, wording and brand. They should never have to write or read platform code to get a change done. Judge every change to this repository against that.

Today the plugin supports mobile: iOS (Swift, SwiftUI) and Android (Kotlin, Jetpack Compose). Desktop is the next product type; nothing in the design should assume there are only two platforms or only mobile ones.

## Names

The repository is `mjm.skill.multipla` and the plugin is `multipla`: the commands are `/multipla:<skill>`, the agents are `multipla:<agent>`, and an app repository is configured by `multipla.json`. The marketplace is `markjackmilian`, so the plugin installs as `multipla@markjackmilian`.

The plugin was first called `multinative`. The design and the plan in `docs/superpowers/` still use that name, and so does any app repository created before the rename, which needs its `multinative.json` renamed to `multipla.json`.

"App repository" means a repository the plugin generates and maintains. "This repository" is the plugin.

## Invariants

Every skill, agent and template exists to uphold these. A change that weakens one needs the maintainer's explicit yes.

1. **Spec first.** No production code changes without a scenario or a brand token that asks for it.
2. **Isolated agents.** A platform agent reads `multipla.json`, `spec/` and its own folder. It never reads another platform's code.
3. **Ambiguity is settled in the spec.** An agent that finds an unclear point returns the question. The answer is written in the spec, so it holds for every platform.
4. **Done means aligned.** Every scenario has a passing test on every platform it applies to.
5. **Agents never edit the spec** and never weaken a test to make it pass.

## Layout

```
.claude-plugin/   plugin.json and marketplace.json: the repository is its own marketplace
skills/           init, feature, fix, status: the orchestration, one SKILL.md each
agents/           ios-swift.md, android-kotlin.md: one file per platform
scripts/          traceability.py (scenario by platform matrix), scaffold.py (creates an app repository)
scripts/tests/    unit tests for the scripts, the templates and the text of skills and agents
templates/        spec/<language>/, ios/, android/: what scaffold.py copies
docs/superpowers/ the original design and plan, in Italian; a record of why v0.1 looks like this, not kept in sync
```

## Commands

```bash
python3 -m unittest discover -s scripts/tests     # all tests, a few seconds
python3 -m unittest scripts.tests.test_traceability -v     # one module
claude plugin validate . --strict                 # the plugin manifest and the frontmatter
claude --plugin-dir "$PWD"                        # try the plugin; run it from an empty folder, then /multipla:init
```

`scripts/traceability.py <app repo>` exits with 0 when the matrix is aligned, 1 when it is not, 2 when the app repository itself is broken. The skills rely on these codes.

## Working here

- **Skills and agents are prose that Claude executes.** Their wording is the behaviour. `scripts/tests/test_plugin_files.py` pins the sentences that matter; when you add a rule to a skill or an agent, add the assertion first.
- `feature` and `fix` share their "not green" section word for word, and a test checks it. Change both together.
- **The unit tests only read text.** They cannot tell whether a skill works. The proof is a real run: load the plugin with `--plugin-dir`, create an app, add a feature, fix a bug, and read what the orchestrator and the agents did. That needs Xcode, XcodeGen, an iOS simulator, the Android SDK and an emulator, and each test run takes minutes.
- **Scripts** run on Python 3.9 with the standard library only. Skills call them through `${CLAUDE_PLUGIN_ROOT}`, never through a relative path.
- **Templates** use `__NAME__` placeholders; `test_templates.py` holds the list of the known ones. Every spec language has the same files.
- **A new platform** is one agent file, one template folder, and the parts of `scaffold.py` and `traceability.py` that must know its test results. If adding one needs more than that, the design has drifted.
- Everything committed here is in English. The spec of an app repository is written in the language its owner picks in the wizard, and the matrix labels follow it (`en` and `it` exist).
- The maintainer works in Italian: talk to them in Italian.

## Where the work is

A first end-to-end run (a shopping-list app, 22 scenarios, both platforms, through creation, evolution and one fix) closed green without hand-written code. It also showed where the plugin is weak:

- **Agents did not ask.** Where the spec was silent they chose and wrote the choice in their notes. Invariant 3 held only because the orchestrator read the notes.
- **What the spec does not state diverges.** Two platforms shipped different placeholder texts and the matrix stayed green.
- **Same scenario, different checks.** One platform asserted what the user sees, the other only the accessibility value. The matrix proves that a test exists and passes, not that two tests check the same thing.
- **Isolation is an instruction, not a block.** One agent stopped every Gradle daemon on the machine.
- **One small app, one run.** Nothing is known yet about larger products, repeatability, or a person who is not also the author.

Mobile is the only product type, and the README lists the other limits of version 0.1.
