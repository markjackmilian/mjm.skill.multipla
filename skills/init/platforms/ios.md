# iOS setup

What `/multipla:init` asks, checks and writes when `ios` is one of the chosen platforms.

## Settings

- **Bundle ID** (`bundle_id`). The identifier of the app. At least two dot-separated segments containing only letters, digits and hyphens.
- **Minimum OS** (`min_os`). Default `18.0`. It must be `17.0` or later, because the app uses SwiftData.
- **Simulator** (`simulator`). The device the tests run on. It is picked during the toolchain check, not asked here.

## Toolchain

Run on macOS:

- `xcodebuild -version`
- `xcodegen --version`
- `xcrun simctl list devices available`

Pick a simulator that runs the chosen minimum iOS or later: prefer the newest plain iPhone and confirm the choice with the user.

What to install when a check fails: Xcode from the App Store; `brew install xcodegen`; a simulator from Xcode's settings, under Components.

## Configuration

```json
"ios": { "bundle_id": "<id>", "min_os": "<version>", "simulator": "<simulator name>" }
```
