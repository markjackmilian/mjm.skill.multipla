# multipla

One functional spec, one native app per platform.

Cross-platform frameworks share code to save cost, and pay for it with an abstraction layer over the native APIs. `multipla` shares the **spec** instead. A Claude Code agent per platform writes the native code, and acceptance scenarios with stable IDs keep the platforms aligned.

It is a Claude Code plugin that covers the whole life of the product: it creates the repository, from an idea or from an app you already have, adds and changes features, and fixes bugs. You talk about behaviour, wording and brand. The agents write and test the platform code.

## Install

```
/plugin marketplace add markjackmilian/mjm.skill.multipla
/plugin install multipla@markjackmilian
```

The plugin needs nothing else installed. The toolchains depend on the platforms you choose: see [Requirements](#requirements).

### Update

From a terminal, first refresh the marketplace, then the plugin:

```bash
claude plugin marketplace update markjackmilian
claude plugin update multipla@markjackmilian
```

Both are needed: without the first, the second answers that you already have the latest version. Then start a new session, or run `/reload-plugins` in the one you have open. `claude plugin list` shows the version you have.

To have updates arrive by themselves, type `/plugin`, open the Marketplaces tab, choose `markjackmilian` and turn on auto-update. It is off by default.

## Quick start

Start Claude Code in an empty folder and say what you want to build:

```
/multipla:go I want an app to keep track of the plants I have to water
```

It asks which language to talk in, finds out what the product is and who uses it, proposes the platforms that fit, and creates the repository when you agree. It is done when one scenario, the launch of the app, passes on every platform.

From then on, in that folder, plain words are enough:

```
the list should also show when each plant was last watered
adding a plant with an empty name still adds it
where do we stand with the app?
```

The first becomes rules and scenarios in the spec, which you approve before anything is built. The second is compared with the spec before any code is touched. The third shows which scenarios pass on which platform.

## How it works

```
my-app/
├── multipla.json           the platforms, their identifiers and the two languages
├── spec/                   the only thing the platforms share
│   ├── product.md
│   ├── brand/tokens.json
│   └── features/F-001-...md
├── ios/                    native project, owned by the iOS agent
├── android/                native project, owned by the Android agent
├── macos-cli/              native project, owned by the general agent
└── trace/                  scenario by platform matrix, generated
```

There is one folder per chosen platform, named after its key. This product has two phone apps and a command-line app for the Mac.

A feature file describes rules, screens and scenarios:

```markdown
### SC-002 Add an item
- Given: no items
- When: I choose `items.add`, enter "Milk" in `item.name`, choose `item.save`
- Then: `items.list` contains a row with the text "Milk"
```

A scenario says what the user does in words that hold on every platform, "choose" and "enter" rather than "tap" or "click". The identifiers in backticks are names every platform must expose to its UI tests: accessibility identifiers on iOS, test tags on Android, a marked line of output in a terminal. Each platform implements the scenario as a native UI test whose name carries the ID (`test_SC002_addItem` in XCUITest, `sc002_addItem` in Compose UI Test). A feature is done when the rows of all its scenarios are green on every platform:

```
| Scenario | iOS | Android | macOS terminal |
|---|---|---|---|
| SC-001 The app launches | pass | pass | pass |
| SC-002 Add an item | pass | pass | pass |
```

Where the app has visual references, every look must be approved too.

A pass counts only for the code and the text it was obtained with. When a file of a platform changed after its last test run, or the text of a scenario changed after its test was written, the cell says `outdated` and the feature is not done. `trace/confirmed.json` records which text each test was checked against; the plugin writes it, and it is committed with the report.

Five rules hold everything together:

1. **Spec first.** No code change without a scenario, a visual reference or a brand token that asks for it.
2. **Isolated agents.** Each platform agent reads `multipla.json`, the spec and its own folder, never another platform's code.
3. **Ambiguity is settled in the spec.** An agent that finds an unclear point returns a question instead of choosing, and the answer applies to every platform.
4. **Done means aligned.** Every scenario has a passing test on every platform it applies to, and every visual reference is approved on every platform it applies to.
5. **Agents never edit the spec** and never weaken a test to make it pass.

## Platforms

Which platforms a product gets is decided when the repository is created: init asks what you are building and for whom, then proposes the platforms that fit. No platform is given in advance and none is excluded. What the plugin requires of a platform is a **contract**, and a platform reaches it in one of two ways:

- **With a pack.** The plugin ships a template, a setup guide and an agent for the platform, proven beforehand. Packs are added over time.
- **Without a pack.** Any other platform, such as a desktop one, or another way of building a platform that has a pack. It writes its contract in `multipla.json`, a general agent generates its project during init, and the launch scenario proves it.

What has been built so far, in real runs from creation to a fix:

| Platform | Built with | Pack | Builds on |
|---|---|---|---|
| iOS | Swift, SwiftUI | yes | macOS |
| Android | Kotlin, Jetpack Compose | yes | macOS |
| macOS, command line | Swift, Swift Package Manager | no | macOS |

Both kinds get the same infrastructure: the spec, the scenarios, the matrix, the branches, and the `feature`, `fix` and `status` commands, which never ask what a platform is built with. The difference is in what was proven before you started: without a pack the first green can take more attempts, and the code grows more idiomatic as the platform's conventions are written down.

### The contract

Every platform keeps the same few things, whatever it is built with:

- a folder named after its key, owned by one agent, with a `CLAUDE.md` that records how the project is built;
- a `run-tests.sh` that builds the app, runs every acceptance test with nobody at the keyboard, and exits with a code other than 0 when something fails;
- one acceptance test per scenario, driven through the user interface, with the scenario ID in its name;
- the outcomes of the last run in a format the matrix reads, JUnit XML or the JSON that Xcode's result tool exports, and a log.

For a pack the plugin knows where all of this is. A platform without a pack says it in `multipla.json`:

```json
"windows": {
  "label": "Windows",
  "built_with": "C#, WinUI 3",
  "tested_with": "<the tool that runs the interface tests>",
  "contract": {
    "tests": "windows/Tests/**/*.cs",
    "test_name": "public\\s+void\\s+(\\w+)\\s*\\(",
    "results": "windows/build/results",
    "results_format": "junit",
    "logs": ["windows/build/test.log"]
  }
}
```

Init decides these values and shows them to you; you are not asked to choose paths. A platform whose screens have visual references has one more, `captures`, the folder where a run leaves their pictures; it is added with the first reference.

## Commands

You do not have to pick one. Say what you want in your own words, or type `/multipla:go` followed by it, and the plugin looks at the folder and at your request and continues with the command that fits:

```
/multipla:go I want an app to keep track of the plants I have to water
/multipla:go the list should also show when each plant was last watered
/multipla:go the reminder comes a day late
/multipla:go
```

In an app repository plain words are enough: its `CLAUDE.md`, written at creation, sends every request about the product there, before any other plugin you have installed. In an empty folder nothing says yet what the folder is for, so type the command the first time.

In an empty folder the first one starts the creation. In an app repository the second one becomes a feature and the third a bug; when it cannot tell a bug from a change, it starts from the bug, which is compared with the spec before anything else. With nothing after it, it shows where things stand. If the creation was interrupted, it resumes it.

The commands it chooses among can also be typed directly:

| Phase | Command | Use it to |
|---|---|---|
| Creation | `/multipla:init` | Create a new app repository: languages, discovery, platform proposal, toolchain check, scaffold, first green matrix |
| Creation, from an app you have | `/multipla:port` | Rebuild an existing app as native ones: inventory, your decisions, one feature at a time |
| Evolution | `/multipla:feature` | Add or change behaviour, the look of a screen or the brand, starting from the spec |
| Maintenance | `/multipla:fix` | Classify a bug against the spec, add a regression scenario, fix it |
| Any time | `/multipla:status` | Show the matrix and explain every gap |

### Creating an app

Run `/multipla:init` in an empty folder. It goes through these steps:

1. **Languages.** It asks which language to talk in and which language to write the spec in. They can differ: you may talk in Italian and keep the spec in English. Both are saved in `multipla.json`, and every later command uses them. Spec templates exist in English and Italian; for any other language init translates the English one.
2. **Discovery.** It asks what the product is, who uses it, where and for how long, what they do most, which devices they have and what the product needs from the device. It tells you what it understood and waits for your confirmation.
3. **Proposal.** It proposes two or three sets of platforms, the recommended one first, each with why it fits, what it costs and what it leaves out, and says which platforms have a pack. You choose one or name your own, including another way of building a platform that has a pack. A platform your machine cannot build is not chosen: init says so and asks whether to start with the others; if none can be built, it stops and creates nothing.
4. **Settings and toolchains.** It asks the app name, the identifier and each platform's own settings, and whether the agents should work with skills of yours. It checks the toolchains of the chosen platforms and installs nothing without your consent.
5. **Scaffold and proof.** It creates the spec and the project of every platform with a pack, has the general agent generate the project of every platform without one, and runs the launch scenario until the matrix is green.
6. **Product and brand.** It drafts the product description from what you said in the discovery, and reviews the brand tokens with you.

Until the configuration is written, init keeps your answers in `multipla-init.md`. If it is interrupted, for example because a toolchain has to be installed, run `/multipla:init` again in the same folder and it resumes from there. The file is never committed and init removes it at the end.

### Porting an app you already have

Run `/multipla:port` in an empty folder, or say to `/multipla:go` that you want an existing app rebuilt. It does not depend on the framework, because the code is not translated: the old app is read, and what it does becomes the spec.

1. **Inventory.** A reader agent goes through the old app and lists what it does and how it looks, each point with the place in the code that proves it. The old app is never changed, and its path stays out of git.
2. **Decisions.** You see the inventory in plain words and choose, by feature, what to keep, change or drop. What looks like a defect is asked, not copied.
3. **Pictures.** You take pictures of the old app, with invented data. They become the visual references of the new one, so that the screens come out nearly identical.
4. **Creation**, as for a new app: the platforms can be others than the old ones.
5. **One feature at a time**, through `/multipla:feature`: you approve the spec of each one and its screens on each platform. It is all on one branch, `port/<name>`.

`port/map.json` records what was found, what you decided and which scenarios cover it. The port is closed when nothing in it is open. A port that is interrupted goes on from there: ask to go on with it.

An app ported this way, with its spec, its history and the old and new screens side by side, is in [multipla-example-port](https://github.com/markjackmilian/multipla-example-port).

This version ports apps that work on the device alone. A server, an outside sign-in, data already on people's devices, the update of an app already in a store, more than one language and animations are recognised in the inventory and said before anything is created.

### Adding or changing a feature

`/multipla:feature` starts with a conversation about what the app should do, in the language chosen at init: no frameworks, no platform names, and no layouts unless you ask for a look. It writes the rules, the screens and the scenarios in the spec and shows you the diff. Approving the spec is the only confirmation it always asks for. Then it dispatches one agent per platform, brings their spec questions back to you, writes your answers into the spec, and finishes when the matrix is green and, where the app has visual references, every look is approved.

### Fixing a bug

`/multipla:fix` asks what you did, what you expected and what happened, then classifies the report against the spec:

| What the spec says | Class | What happens |
|---|---|---|
| It describes the behaviour and the app contradicts it | Platform bug | A regression scenario, then a fix on the affected platform |
| Nothing about this case | Spec gap | A new rule and its scenarios, which decide the behaviour, implemented on every platform |
| What the app does, and that is what you dislike | Spec error | It stops and continues with `/multipla:feature` |

Every platform gets the regression test, including those where nobody saw the bug: there it either passes at once or reveals the same bug. A look that a reference already decides is the exception: the reference is its check, and no scenario is added.

### How the screens look

A platform arranges a screen the way its users expect, and most screens need nothing more. When you want the look of one decided, give the plugin a picture of it, or describe it: it becomes a **visual reference** in the spec, such as `cart.full.light`, with its layout in words in `spec/ui/`. From then on the reference wins over the platform's own habits, down to the controls. The platform keeps only what the system draws, its way back, its safe areas, accessibility and its system font.

The test that brings the app to that state also takes a picture of it. A reviewer agent compares the two, the differences go back to the platform's agent, and what is left is shown to you side by side in a local page, `trace/ui/review.html`. Once you have looked, only what you name is corrected further. Only you approve a look. An approval lapses when the reference, its layout in words or the brand tokens change, or when the screen comes out looking different, for example with a new icon. `/multipla:status` says so. To change a look, say it in words or give a new picture: it replaces the one the platforms followed, and every platform is reviewed again.

The brand can hold more than the four colors: named colors, text sizes, spacing and corners in `spec/brand/tokens.json`, and icons, images and fonts in `spec/brand/assets/`.

### Branches and commits

`feature` and `fix` put each change on its own branch, `feature/F-<nnn>-<slug>` or `fix/SC-<nnn>-<slug>`, when they start from `main` or `master`; on any other branch they stay where you are. The spec, the code of every platform and the report land together on that branch, as separate commits. The skills never merge or push it. When the repository holds work that is not committed yet, they show it and ask before they start, so that it does not end up in their commits.

## Your own way of working

The plugin fixes what keeps the platforms aligned: the spec, the contract and the five rules. It does not fix how the code gets written. Every platform agent has a work cycle of its own, the test first and then the smallest code that passes it, and that is enough to use the plugin with nothing else installed.

If you already work with skills you like, the agents can work with them too. Init asks which ones, and writes them in `multipla.json`:

```json
"agent_skills": [
  { "name": "superpowers:test-driven-development", "when": "writing a test and the code that makes it pass" }
]
```

A skill listed there reaches the agent of every platform. One listed inside a platform's entry, under the same key, reaches that agent only, which is where a skill about one toolkit belongs. Any skill installed in your Claude Code can be named: from a plugin, your personal ones, the project's. The example is only an example; the plugin depends on none.

Each agent invokes its skills at the moment you said, and follows them inside its own folder. A skill does not change what an agent may read and write, what the spec says, when a scenario is done, or who commits: where a skill asks for one of those, the agent leaves it out and says so in its report. If a skill is not installed on the machine, the agent works with its own cycle and reports that too. You can change the list at any time by editing `multipla.json`.

## Requirements

You need the toolchain only for the platforms you choose.

- macOS with Python 3.9 or later
- A platform without a pack: whatever builds it and runs its interface tests from a command line; init lists and checks it
- iOS: Xcode 16 or later, [XcodeGen](https://github.com/yonaskolb/XcodeGen), an iOS simulator
- Android: JDK 17 to 24 (21 recommended; the pinned Gradle 8.14 does not run on newer JDKs), the Android SDK with platform-tools, platform 36 and Build-Tools 35.0.0 (Gradle downloads the Build-Tools on the first build if they are missing), an emulator image

## Limits of version 0.4

Version 0.1 was run end to end once, on a small shopping-list app: 22 scenarios on both mobile platforms, through creation, a feature change and one fix. That run closed green without hand-written code, and it showed some of the limits below.

Version 0.2 replaced the fixed mobile wizard with the two languages, the discovery, the platform proposal, the contract and the platforms without a pack. It was run end to end once on the smallest case: a command-line app for macOS, one platform without a pack, with one skill of the owner's for the agent, through creation, a feature of nine scenarios and one fix. A third run put the iOS pack beside that command-line platform, through creation, a feature and a fix, 17 scenarios. Both closed green without hand-written code.

Version 0.3 added the visual references. They were run end to end once, on one booking screen of an existing cross-platform app, built from two pictures of it on both packs: creation, a feature, a change of the look and a bug of the look, 17 scenarios. It closed green, with four looks approved and no hand-written code.

Version 0.4 added the port of an existing app. It was run end to end once, on a small public sample made with a cross-platform framework, rebuilt with both packs from pictures of its iPhone version: 106 entries in the inventory, 122 scenarios, nine states of its screens in light and dark, 58 dollars of Sonnet at API prices, a day. It closed green without hand-written code. What the run showed was then corrected in the skills and the agents, and those corrections have not been through another port.

- Only iOS and Android have a pack. The one platform built without a pack so far is a command-line app, the easiest interface to test: a desktop or web interface without a pack is untried.
- No product has yet had two platforms without a pack.
- On macOS, interface tests of an app with a window need Automation Mode, which only you can turn on. Without it such a platform cannot be tested unattended.
- An agent working with a skill of yours was tried once, with one skill. It followed the skill and said where it departed from it.
- Plain words reach the plugin reliably only inside an app repository. In an empty folder another plugin may answer first: type `/multipla:go`.
- A platform must be built and tested on the machine Claude Code runs on. The two packs need macOS.
- A platform without a pack depends on what the model knows about it, and on that platform having a way to run interface tests unattended.
- Agent isolation relies on the agents' instructions, not on a technical block. The general agent is told which folder is its own in the brief.
- The matrix proves that a test exists and passes on each platform. It does not prove that two tests check the same thing; the shared identifiers, data and expected results in the scenario are what keeps them equivalent.
- What the spec does not state can differ between platforms while the matrix stays green, for example a placeholder text. If it matters, write it in a scenario.
- Agents are told to return a question when the spec is unclear. In both runs of version 0.2 an agent chose instead and wrote the choice in its report notes. The skills now take such a note back to you and into the spec. In the third run this caught a difference between two platforms that the matrix showed as green, and it cost extra rounds of agents: say that a point may differ between platforms when it does not matter to you.
- The matrix reads the results of the last test run. It says `outdated` when a file of the platform changed since then, and it relies on git to tell the platform's files from build output: without git it looks at the test files only.
- Only the text of the scenarios is followed. A change to a rule, a screen or a brand token that touches no scenario makes nothing `outdated`: if it was interrupted before the agents worked on it, the matrix does not show it. A screen with references is different: its approval lapses when the layout, the picture or the tokens change.
- Visual references were tried on two products, both on the two packs: one full screen, then nine states of six screens. A platform without a pack is untried.
- An inventory can miss a rule and nobody notices: the check finds the files nobody accounted for, not what is missing from a file that was read. Against a list of 142 behaviours made by hand, the first reading of the sample had 89 in full and 23 in part. Use the new app beside the old one before you trust it.
- The port was tried on one small app that works on the device alone. A large one, and another framework, are untried.
- Colors and text sizes that neither the tokens nor the words give are estimated from the picture, by each agent on its own.
- What a capture leaves out, such as the status bar, is not compared: look at the running app too.
- A reference is compared on one device, the one the tests run on. Other screen sizes, larger text and the states between two references are not looked at.
- Test runs take minutes, and grow with the scenarios: 122 on an iPhone simulator took over 20. The skills and agents run them in the background and wait. While an agent works it runs only the tests it needs, where `run-tests.sh` takes scenario IDs: a repository created before version 0.4 does not have it.
- The platforms are chosen at init. Adding one to an existing repository is not possible yet, so a product cannot start on one family and reach another later.
- A repository created with version 0.1 has no `conversation_language` in `multipla.json`. The commands then talk in the language you write in; add the field to fix the language.
- No shared API contracts, no CI setup, no store release.

## Development

```bash
python3 -m unittest discover -s scripts/tests -v
claude plugin validate . --strict
claude plugin eval . --tag smoke --scaffold --allow-tools Bash Write Edit --no-publish
claude --plugin-dir /path/to/mjm.skill.multipla
```

Run the last command from an empty folder: `/multipla:init` scaffolds into the current directory.

The third command runs the eval suite in `evals/`: real sessions with the plugin loaded, each graded on what it did and not on what the skills say. The `smoke` cases check which skill a request in plain words reaches and what that skill does first, with and without the plugin, and take a few seconds each. `--tag slow` runs the cases that start an agent and read its report. The cases start from a small app repository whose only platform is a command-line app in Python, so the suite needs Python and nothing else; `--scaffold` lets each case copy it into the folder of the run, and `--no-publish` keeps the report on your machine.

A case is one turn. What a skill does after your answer, a whole feature from the approval to the commit, and the packs with their toolchains are not covered: for those the proof is still a real run.

[.claude/CLAUDE.md](.claude/CLAUDE.md) states the purpose of the project, the rules every change must keep and how to work on the skills, the agents and the scripts.

## License

MIT
