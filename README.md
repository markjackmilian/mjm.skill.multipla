# multipla

One functional spec, one native app per platform.

Cross-platform frameworks share code to save cost, and pay for it with an abstraction layer over the native APIs. `multipla` shares the **spec** instead. A Claude Code agent per platform writes the native code, and acceptance scenarios with stable IDs keep the platforms aligned.

It is a Claude Code plugin that covers the whole life of the product: it creates the repository, adds and changes features, and fixes bugs. In every phase you talk about behaviour, wording and brand. The agents write and test the platform code.

Version 0.1 supports mobile: iOS (Swift, SwiftUI) and Android (Kotlin, Jetpack Compose).

## How it works

```
my-app/
├── multipla.json           active platforms and identifiers
├── spec/                   the only thing the platforms share
│   ├── product.md
│   ├── brand/tokens.json
│   └── features/F-001-...md
├── ios/                    native project, owned by the iOS agent
├── android/                native project, owned by the Android agent
└── trace/report.md         scenario by platform matrix, generated
```

A feature file describes rules, screens and scenarios:

```markdown
### SC-002 Add an item
- Given: no items
- When: I tap `items.add`, type "Milk" in `item.name`, tap `item.save`
- Then: `items.list` contains a row with the text "Milk"
```

The identifiers in backticks are names every platform must expose to its UI tests: accessibility identifiers on iOS, test tags on Android. Each platform implements the scenario as a native UI test whose name carries the ID (`test_SC002_addItem` in XCUITest, `sc002_addItem` in Compose UI Test). A feature is done when the rows of all its scenarios are green on every platform:

```
| Scenario | iOS | Android |
|---|---|---|
| SC-001 The app launches | pass | pass |
| SC-002 Add an item | pass | pass |
```

Five rules hold everything together:

1. **Spec first.** No code change without a scenario or a brand token that asks for it.
2. **Isolated agents.** Each platform agent reads `multipla.json`, the spec and its own folder, never another platform's code.
3. **Ambiguity is settled in the spec.** An agent that finds an unclear point returns a question instead of choosing, and the answer applies to every platform.
4. **Done means aligned.** Every scenario has a passing test on every platform it applies to.
5. **Agents never edit the spec** and never weaken a test to make it pass.

## Install

```
/plugin marketplace add markjackmilian/mjm.skill.multipla
/plugin install multipla@markjackmilian
```

## Commands

| Phase | Command | Use it to |
|---|---|---|
| Creation | `/multipla:init` | Create a new app repository: wizard, toolchain check, scaffold, first green matrix |
| Evolution | `/multipla:feature` | Add or change behaviour, or the brand, starting from the spec |
| Maintenance | `/multipla:fix` | Classify a bug against the spec, add a regression scenario, fix it |
| Any time | `/multipla:status` | Show the matrix and explain every gap |

### Creating an app

Run `/multipla:init` in an empty folder. It asks the product type, the platforms, the app name, the identifiers, the minimum OS versions and the language of the spec. It checks the toolchains and installs nothing without your consent, scaffolds the spec and one native project per platform, and runs the launch scenario until the matrix is green. Then it guides you through the product description and the brand tokens.

### Adding or changing a feature

`/multipla:feature` starts with a conversation about what the app should do: no frameworks, no layouts, no platform names. It writes the rules, the screens and the scenarios in the spec and shows you the diff. Approving the spec is the only confirmation it always asks for. Then it dispatches one agent per platform, brings their spec questions back to you, writes your answers into the spec, and finishes when the matrix is green.

### Fixing a bug

`/multipla:fix` asks what you did, what you expected and what happened, then classifies the report against the spec:

| What the spec says | Class | What happens |
|---|---|---|
| It describes the behaviour and the app contradicts it | Platform bug | A regression scenario, then a fix on the affected platform |
| Nothing about this case | Spec gap | A new scenario that decides the behaviour, implemented on every platform |
| What the app does, and that is what you dislike | Spec error | It stops and continues with `/multipla:feature` |

Every platform gets the regression test, including those where nobody saw the bug: there it either passes at once or reveals the same bug.

### Branches and commits

`feature` and `fix` put each change on its own branch, `feature/F-<nnn>-<slug>` or `fix/SC-<nnn>-<slug>`, when they start from `main` or `master`; on any other branch they stay where you are. The spec, the code of every platform and the report land together on that branch, as separate commits. The skills never merge or push it.

## Requirements

You need the toolchain only for the platforms you choose.

- macOS with Python 3.9 or later
- iOS: Xcode 16 or later, [XcodeGen](https://github.com/yonaskolb/XcodeGen), an iOS simulator
- Android: JDK 17 to 24 (21 recommended; the pinned Gradle 8.14 does not run on newer JDKs), the Android SDK with platform-tools, platform 36 and Build-Tools 35.0.0 (Gradle downloads the Build-Tools on the first build if they are missing), an emulator image

## Limits of version 0.1

Version 0.1 has been run end to end once, on a small shopping-list app: 22 scenarios on both platforms, through creation, a feature change and one fix. That run closed green without hand-written code, and it showed some of the limits below.

- Mobile only; desktop and web are not supported yet.
- Agent isolation relies on the agents' instructions, not on a technical block.
- The matrix proves that a test exists and passes on each platform. It does not prove that two tests check the same thing; the shared identifiers, data and expected results in the scenario are what keeps them equivalent.
- What the spec does not state can differ between platforms while the matrix stays green, for example a placeholder text. If it matters, write it in a scenario.
- Agents are told to return a question when the spec is unclear. In the first run they chose instead and wrote the choice in their report notes.
- The matrix reads the results of the last test run. Run the tests before trusting it.
- Test runs take minutes. The skills and agents run them in the background and wait.
- The platforms are chosen at init. Adding one to an existing repository is not possible yet.
- No shared API contracts, no CI setup, no store release.

## Development

```bash
python3 -m unittest discover -s scripts/tests -v
claude plugin validate . --strict
claude --plugin-dir /path/to/mjm.skill.multipla
```

Run the last command from an empty folder: `/multipla:init` scaffolds into the current directory.

[.claude/CLAUDE.md](.claude/CLAUDE.md) states the purpose of the project, the rules every change must keep and how to work on the skills, the agents and the scripts.

## License

MIT
