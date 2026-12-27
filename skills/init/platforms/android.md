# Android setup

What `/multipla:init` asks, checks and writes when `android` is one of the chosen platforms.

## Settings

- **Application ID** (`application_id`). The identifier of the app. At least two dot-separated segments, each starting with a letter and containing only letters, digits and underscores. It becomes the Kotlin package, so no segment may be a Kotlin or Java keyword.
- **Minimum SDK** (`min_sdk`). Default `26`. It must be from `21` to `36`.
- **AVD** (`avd`). The emulator image the tests run on. It is picked during the toolchain check, not asked here.

## Toolchain

Run:

- `"${JAVA_HOME:+$JAVA_HOME/bin/}java" -version`
- the folder `${ANDROID_HOME:-$HOME/Library/Android/sdk}/platforms/android-36` exists
- `"${ANDROID_HOME:-$HOME/Library/Android/sdk}/platform-tools/adb" version`
- `"${ANDROID_HOME:-$HOME/Library/Android/sdk}/emulator/emulator" -list-avds`

The JDK must be version 17 to 24: the pinned Gradle 8.14 does not run on newer ones. Pick an AVD whose API level is the chosen `min_sdk` or higher and confirm the choice with the user.

What to install when a check fails: `brew install --cask temurin@21` for the JDK; the SDK platform, the platform-tools and an AVD from Android Studio.

If the JDK found is not a supported one but another is installed, `JAVA_HOME` must be set in the environment Claude Code starts from: an `export` in one shell call does not reach the later test runs. Tell the user to add, for example, `export JAVA_HOME=$(/usr/libexec/java_home -v 21)` to the shell profile, restart Claude Code and run `/multipla:init` again.

The build uses Android Build-Tools 35.0.0. If `$ANDROID_HOME/build-tools/35.0.0` is missing, Gradle downloads it into the SDK during the first build: tell the user before running the tests and go on only with their consent.

## Configuration

```json
"android": { "application_id": "<id>", "min_sdk": <number>, "avd": "<avd name>" }
```
