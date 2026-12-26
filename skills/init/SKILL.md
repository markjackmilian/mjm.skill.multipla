---
name: init
description: Use when starting a new multinative app repository. Asks the product type and the platforms, checks the native toolchains, scaffolds the functional spec and one native project per platform, and proves the build and test chain with a single launch scenario.
---

# multinative: init

Create an app repository where the functional spec is the only thing the platforms share. Each platform gets its own native project; acceptance scenarios with stable IDs keep them aligned.

## Rules

- Ask one question at a time and propose a default for each.
- Install nothing without the user's explicit consent.
- The scaffold is valid only when the traceability check exits with 0. Do not move on before that.

## Steps

### 1. Target folder

Work in the current directory. If it already contains `multinative.json`, an earlier init may have been interrupted:

- If none of `spec/`, `ios/` and `android/` exist, show the configuration, confirm it with the user, run the checks of step 3 and resume at step 5.
- If `spec/` and the folder of every platform in `multinative.json` exist but were never committed (`git log --oneline -- multinative.json` prints no commit), run the checks of step 3 and resume at step 6.
- If only some of those folders exist and nothing was committed, the scaffold itself was interrupted. Name the folders it left, delete them only with the user's consent, run the checks of step 3 and resume at step 5.
- Otherwise the repository is already set up: stop and suggest `/multinative:status`.

If it contains `spec/`, `ios/` or `android/` without `multinative.json`, say the folder is not empty and ask for another one.

### 2. Wizard

Ask, in this order:

1. **Product type.** Only `mobile` is supported. If the user wants desktop or web, say it is not available yet and stop.
2. **Platforms.** `ios`, `android` or both.
3. **App name.** It must contain at least one Latin letter and must not start with a digit. It may contain only letters, digits, spaces, hyphens, underscores, dots and straight apostrophes.
4. **Identifiers.** A reverse-DNS identifier, by default the same for the iOS bundle ID and the Android application ID. Use at least two dot-separated segments, each starting with a letter and containing only letters and digits, so that it is valid on both platforms.
5. **Minimum OS.** Defaults: iOS `18.0`, Android `minSdk` `26`. iOS must be `17.0` or later, because the app uses SwiftData; Android must be from `21` to `36`.
6. **Spec language.** The language the functional spec is written in, as a two-letter lowercase code. Spec templates exist for `en` and `it`; other languages start from the English template.

### 3. Toolchain check

Run the checks for the chosen platforms and show the result as a list.

- Always: `python3 --version` (3.9 or later).
- iOS: `xcodebuild -version`, `xcodegen --version`, `xcrun simctl list devices available`. Pick a simulator that runs the chosen minimum iOS or later: prefer the newest plain iPhone and confirm the choice with the user.
- Android: `"${JAVA_HOME:+$JAVA_HOME/bin/}java" -version`, the folder `${ANDROID_HOME:-$HOME/Library/Android/sdk}/platforms/android-36`, `"${ANDROID_HOME:-$HOME/Library/Android/sdk}/platform-tools/adb" version`, and `"${ANDROID_HOME:-$HOME/Library/Android/sdk}/emulator/emulator" -list-avds`. The JDK must be version 17 to 24: the pinned Gradle 8.14 does not run on newer ones. Pick an AVD whose API level is the chosen `minSdk` or higher and confirm the choice with the user.

If something is missing, stop and say how to install it (`brew install xcodegen`, Xcode from the App Store, `brew install --cask temurin@21` for the JDK, the SDK platform, the platform-tools and an AVD from Android Studio). Continue only when every check passes.

If the JDK found is not a supported one but another is installed, `JAVA_HOME` must be set in the environment Claude Code starts from: an `export` in one shell call does not reach the later test runs. Tell the user to add, for example, `export JAVA_HOME=$(/usr/libexec/java_home -v 21)` to the shell profile, restart Claude Code and run `/multinative:init` again.

The Android build uses Android Build-Tools 35.0.0. If `$ANDROID_HOME/build-tools/35.0.0` is missing, Gradle downloads it into the SDK during the first build: tell the user before running the tests and go on only with their consent.

### 4. Configuration

Write `multinative.json` and show it to the user before continuing:

```json
{
  "product": "mobile",
  "name": "<app name>",
  "spec_language": "<code>",
  "platforms": {
    "ios": { "bundle_id": "<id>", "min_os": "<version>", "simulator": "<simulator name>" },
    "android": { "application_id": "<id>", "min_sdk": <number>, "avd": "<avd name>" }
  }
}
```

Include only the chosen platforms.

### 5. Scaffold

Run `git init` if the folder is not a git repository yet, then:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scaffold.py" .
```

If it exits with 2, show the message, correct `multinative.json` with the user and run it again. It checks the whole configuration before it writes anything. Only a disk error can leave some folders behind: name them and delete them only with the user's consent before running it again.

### 6. Prove the chain

Run each platform's tests, then the traceability check:

```bash
ios/run-tests.sh
android/run-tests.sh
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

The first run compiles everything and starts the simulator and the emulator. Run the two platform scripts in the background and wait for both to finish; a foreground command is cut off after 10 minutes.

The check must exit with 0 and show `SC-001` passing on every platform. If it does not, this is a toolchain problem and not a feature problem: read `ios/build/xcodebuild.log` or `android/build/gradle-test.log`, explain the cause to the user and fix it before going on. If a script fails before writing its log, read the script's own output first.

### 7. First commit

Add only what init created, since the folder may hold unrelated files. Leave out the folder of a platform that was not chosen:

```bash
git add multinative.json spec trace ios android
git commit -m "chore: scaffold multinative app"
```

### 8. Product and brand

Guide the user through `spec/product.md`, one section at a time: purpose, glossary, data model. Use plain words and no technology names. Then review `spec/brand/tokens.json` with the user: the four colors in light and dark, and the typography family. Commit:

```bash
git add spec
git commit -m "spec: product and brand"
```

The platform agents apply the brand tokens when they implement the first feature. Later brand changes go through `/multinative:feature`.

### 9. Next step

Show the matrix from `trace/report.md` and offer `/multinative:feature` for the first real feature.
