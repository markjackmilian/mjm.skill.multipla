# multipla

One functional spec, one native app per platform.

Cross-platform frameworks share code to save cost, and pay for it with an abstraction layer over the native APIs. `multipla` shares the **spec** instead. A Claude Code agent per platform writes the native code, and acceptance scenarios with stable IDs keep the platforms aligned.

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

Four rules hold everything together:

1. **Spec first.** No code change without a scenario or a brand token that asks for it.
2. **Isolated agents.** Each platform agent reads the spec and its own folder, never another platform's code.
3. **Ambiguity is settled in the spec**, so the answer applies to every platform.
4. **Done means aligned.** Every scenario has a passing test on every platform it applies to.

## Install

```
/plugin marketplace add markjackmilian/mjm.skill.multipla
/plugin install multipla@markjackmilian
```

## Commands

| Command | Use it to |
|---|---|
| `/multipla:init` | Create a new app repository: wizard, toolchain check, scaffold, first green matrix |
| `/multipla:feature` | Add or change behaviour, or the brand, starting from the spec |
| `/multipla:fix` | Classify a bug against the spec, add a regression scenario, fix it |
| `/multipla:status` | Show the matrix and explain every gap |

`feature` and `fix` put each change on its own branch, `feature/F-<nnn>-<slug>` or `fix/SC-<nnn>-<slug>`, when they start from `main` or `master`; on any other branch they stay where you are. The spec, the code of every platform and the report land together on that branch, as separate commits. The skills never merge or push it.

## Requirements

You need the toolchain only for the platforms you choose.

- macOS with Python 3.9 or later
- iOS: Xcode 16 or later, [XcodeGen](https://github.com/yonaskolb/XcodeGen), an iOS simulator
- Android: JDK 17 to 24 (21 recommended; the pinned Gradle 8.14 does not run on newer JDKs), the Android SDK with platform-tools, platform 36 and Build-Tools 35.0.0 (Gradle downloads the Build-Tools on the first build if they are missing), an emulator image

## Limits of version 0.1

- Mobile only; desktop and web are not supported yet.
- Agent isolation relies on the agents' instructions, not on a technical block.
- The matrix proves that a test exists and passes on each platform. It does not prove that two tests check the same thing; the shared identifiers, data and expected results in the scenario are what keeps them equivalent.
- The matrix reads the results of the last test run. Run the tests before trusting it.
- Test runs take minutes. The skills and agents run them in the background and wait.
- The platforms are chosen at init. Adding one to an existing repository is not possible yet.
- No shared API contracts, no CI setup, no store release.

## Development

```bash
python3 -m unittest discover -s scripts/tests -v
claude plugin validate .
claude --plugin-dir /path/to/mjm.skill.multipla
```

Run the last command from an empty folder: `/multipla:init` scaffolds into the current directory.

## License

MIT
