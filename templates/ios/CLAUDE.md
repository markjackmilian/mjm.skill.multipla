# iOS conventions

This folder is the iOS app of a multipla repository. The functional spec in
`../spec/` is the source of truth. This file records how this project is built.

- UI: SwiftUI. Persistence: SwiftData. Minimum OS: __IOS_MIN_OS__.
- The Xcode project is generated. Edit `project.yml`, never the `.xcodeproj`.
  Files added under `App/` and `UITests/` are picked up automatically.
- Run the tests only with `./run-tests.sh`. It regenerates the project, runs
  XCUITest on the "__IOS_SIMULATOR__" simulator and writes
  `build/test-results.json`. The full log is `build/xcodebuild.log`.
  `./run-tests.sh SC-014 SC-015` runs only the tests of those scenarios; the
  others then count as not run.
- One UI test per scenario, named `test_SC<nnn>_<summary>`, for example
  `test_SC002_addItem`.
- Every identifier written in backticks in the spec is an
  `accessibilityIdentifier`.
- Tests launch the app with the `-resetState` argument. The app must start
  with no data when it receives it.
- A scenario with a `Reference:` line saves a picture with `capture("<reference>")`
  from `UITests/Capture.swift`, and its steps run inside `inMode(.light)` or
  `inMode(.dark)`. `./run-tests.sh` leaves the pictures in `build/captures/`.
- Do not read the folder of any other platform.

Add project-specific decisions below this line.
