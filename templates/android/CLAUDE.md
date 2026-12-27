# Android conventions

This folder is the Android app of a multipla repository. The functional
spec in `../spec/` is the source of truth. This file records how this project
is built.

- UI: Jetpack Compose with Material 3. Persistence: Room. Minimum SDK:
  __ANDROID_MIN_SDK__.
- Dependencies and versions live in `gradle/libs.versions.toml`.
- Run the tests only with `./run-tests.sh`. It starts the "__ANDROID_AVD__"
  emulator when none is running, runs the instrumented Compose UI tests and
  leaves JUnit XML in `app/build/outputs/androidTest-results/`. The full log
  is `build/gradle-test.log`.
- One UI test per scenario, named `sc<nnn>_<summary>`, for example
  `sc002_addItem`, annotated with `@Test`.
- Every identifier written in backticks in the spec is a `Modifier.testTag`.
- Every test starts from an app with no data.
- Do not read the folder of any other platform.

Add project-specific decisions below this line.
