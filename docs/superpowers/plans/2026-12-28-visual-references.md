# Visual References Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** let the owner of an app decide how a screen looks, have every platform match it nearly identically, and let nobody but the user approve the result.

**Architecture:** a reference is a named picture in `spec/ui/`, described in words beside it. A scenario names it, and the scenario's own UI test saves a capture of the screen. `visuals.py` pairs references and captures and records approvals; the `ui-reviewer` agent lists the differences between the two; `feature` and `fix` send the defects back to the platform's agent and bring the rest to the user.

**Tech Stack:** Python 3.9 with the standard library only; XCUITest; Compose UI Test and the instrumentation of Android; Markdown skills and agents of a Claude Code plugin.

**Spec:** `docs/superpowers/specs/2026-12-28-port-design.md`, section **Visual fidelity**. This is Plan 1 of its **Order of the work**.

**State of the code below:** Tasks 1 to 7 and the documentation of Task 9 were written and applied one after the other to a copy of this repository at `adeb5f1`. At each task the new tests failed first and then all the unit tests passed. The helpers of Task 2 ran on an iPhone 17 simulator and a Pixel 9 emulator, up to the approval. Not tried yet: the eval cases, and any agent or skill working with the new texts. Tasks 5 to 8 are where those are tried.

## Global Constraints

- Everything committed is in English. The maintainer is talked to in Italian.
- Scripts run on Python 3.9 with the standard library only. Every file starts with `from __future__ import annotations`. Skills call them through `${CLAUDE_PLUGIN_ROOT}`.
- An app repository without references behaves exactly as before. The template of the spec does not change.
- `captures` is optional. The five invariants of `.claude/CLAUDE.md` hold: agents never edit the spec, and no agent reads another platform's code or its pictures.
- No skill names a platform, its agent or its tools. No skill or agent names somebody else's skill.
- The three platform agents keep their shared sections word for word, and so do `feature` and `fix`.
- When a rule is added to a skill or an agent, its assertion comes first.
- Always pass `--no-publish` to `claude plugin eval`: without it the report is uploaded.
- Work on a branch, `git switch -c feature/visual-references`. Another session may share this checkout: run `git status --short` before each commit and add files by name. Push only when the maintainer asks.
- The version goes from 0.2.2 to 0.3.0 once, in Task 9, before anything is pushed.

## Files

| File | Responsibility |
|---|---|
| `scripts/platforms.py` | The `captures` field, in the packs and in a contract |
| `scripts/pictures.py` (new) | Reads a PNG and tells whether two captures show the same thing |
| `scripts/visuals.py` (new) | References, their state on each platform, the review page, approvals |
| `scripts/traceability.py` | Does not take a capture for code |
| `templates/ios`, `templates/android` | One helper file each that saves a capture, and a `run-tests.sh` that collects them |
| `agents/ui-reviewer.md` (new) | Lists the differences between a capture and its reference |
| `agents/ios-swift.md`, `android-kotlin.md`, `platform.md` | The reference wins over the platform's habits; the `Look` line; the `look:` note |
| `skills/feature`, `fix`, `status` | Write references, have captures reviewed, ask for approval, show the state |
| `skills/init/without-a-pack.md` | Documents the field |
| `evals/reviewer-finds-the-differences` (new) | Two drawn pictures with planted differences |

Blocks marked `diff` are exact: apply them with `git apply`, or by hand with the same result.

---


### Task 1: The `captures` field of the contract

**Files:**
- Modify: `scripts/platforms.py`, `scripts/traceability.py`, `skills/init/without-a-pack.md`
- Test: `scripts/tests/test_platforms.py`, `scripts/tests/test_traceability.py`

**Interfaces:**
- Produces: `Platform.captures: str`, a path relative to the app repository, `""` when the contract names none. The packs have `ios/build/captures` and `android/build/captures`. A file under it is never read as code by `traceability.changed_since_the_run(repo, platform)`.

`captures` stays out of `CONTRACT_FIELDS`, which lists the mandatory ones: an app repository without references must keep working unchanged.

- [ ] **Step 1: Write the failing tests**

Change `scripts/tests/test_platforms.py`:

```diff
--- a/scripts/tests/test_platforms.py
+++ b/scripts/tests/test_platforms.py
@@ -79,7 +79,7 @@ class PacksTest(unittest.TestCase):
             self.assertIn(platform.results_format, p.RESULT_FORMATS, key)
             self.assertIsNotNone(platform.test_func, key)
             self.assertTrue(platform.logs, key)
-            for path in (platform.test_glob, platform.results) + platform.logs:
+            for path in (platform.test_glob, platform.results, platform.captures) + platform.logs:
                 self.assertTrue(path.startswith(key + "/"), "%s: %s" % (key, path))
 
     def test_every_agent_template_and_guide_belongs_to_a_pack(self):
@@ -104,7 +104,7 @@ class PacksTest(unittest.TestCase):
         text = p.CONTRACT_GUIDE.read_text(encoding="utf-8")
         for heading in ("## Settings", "## Toolchain", "## Contract", "## Configuration"):
             self.assertIn("\n%s\n" % heading, text, heading)
-        for field in p.CONTRACT_FIELDS:
+        for field in p.CONTRACT_FIELDS + ("captures",):
             self.assertIn("`%s`" % field, text, field)
 
     def test_the_result_formats_are_the_ones_the_matrix_reads(self):
@@ -143,6 +143,15 @@ class ActivePlatformsTest(unittest.TestCase):
         self.assertEqual(platform.results_format, "junit")
         self.assertEqual(platform.logs, ("windows/build/test.log",))
 
+    def test_the_captures_folder_is_optional_and_stays_inside_the_platform(self):
+        self.assertEqual(self.active({"windows": DESKTOP})[0].captures, "")
+        (platform,) = self.active({"windows": custom(captures="windows/build/captures")})
+        self.assertEqual(platform.captures, "windows/build/captures")
+        for wrong in ("build/captures", "windows/../ios/build", "windows/", "", 3, None):
+            self.assert_rejected(
+                {"windows": custom(captures=wrong)}, "platforms.windows.contract.captures"
+            )
+
     def test_packs_and_other_platforms_live_together_in_their_order(self):
         platforms = self.active({"windows": DESKTOP, "ios": IOS})
         self.assertEqual([platform.key for platform in platforms], ["windows", "ios"])
```

Change `scripts/tests/test_traceability.py`:

```diff
--- a/scripts/tests/test_traceability.py
+++ b/scripts/tests/test_traceability.py
@@ -1007,5 +1007,12 @@ class RealResultsTest(RepoCase):
         self.assertEqual(t.read_results(self.repo, t.PLATFORMS["android"]), {"sc001_appLaunches": t.PASS})
 
 
+class CapturesTest(unittest.TestCase):
+    def test_a_capture_is_what_a_run_writes_and_not_code(self):
+        ios = t.PLATFORMS["ios"]
+        self.assertFalse(t._is_app_or_test_code("ios/build/captures/cart.full.light.png", ios))
+        self.assertTrue(t._is_app_or_test_code("ios/App/Assets.xcassets/cart.png", ios))
+
+
 if __name__ == "__main__":
     unittest.main()
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: FAIL, with these and no others: `test_a_pack_is_complete`, `test_the_captures_folder_is_optional_and_stays_inside_the_platform`, `test_the_guide_for_a_platform_without_a_pack_exists`, `test_a_capture_is_what_a_run_writes_and_not_code`.

- [ ] **Step 3: Add the field**

Change `scripts/platforms.py`:

```diff
--- a/scripts/platforms.py
+++ b/scripts/platforms.py
@@ -80,6 +80,8 @@ class Platform:
     results: str = ""
     results_format: str = ""
     logs: Tuple[str, ...] = ()
+    # Where run-tests.sh leaves one PNG per visual reference; "" when it leaves none.
+    captures: str = ""
     # Test sources use // and /* */ comments, which must not be read as tests.
     c_comments: bool = False
 
@@ -108,6 +110,7 @@ CATALOG: Tuple[Platform, ...] = (
         results="ios/build/test-results.json",
         results_format="xcresult",
         logs=("ios/build/xcodebuild.log",),
+        captures="ios/build/captures",
     ),
     Platform(
         key="android",
@@ -132,6 +135,7 @@ CATALOG: Tuple[Platform, ...] = (
         results="android/app/build/outputs/androidTest-results",
         results_format="junit",
         logs=("android/build/gradle-test.log", "android/build/emulator.log"),
+        captures="android/build/captures",
     ),
 )
 
@@ -205,6 +209,11 @@ def self_described(key: str, settings: dict) -> Platform:
             "%s.tests: in a glob, ** must be a whole folder name, as in %s/tests/**/*.ext: %r"
             % (where, key, contract["tests"])
         )
+    if "captures" in contract and not _inside(key, contract["captures"]):
+        raise RepositoryError(
+            "%s.captures must be a folder inside %s/, relative to the repository: %r"
+            % (where, key, contract["captures"])
+        )
     logs = contract["logs"]
     if not isinstance(logs, list) or not logs or not all(_inside(key, log) for log in logs):
         raise RepositoryError(
@@ -238,6 +247,7 @@ def self_described(key: str, settings: dict) -> Platform:
         results=contract["results"],
         results_format=contract["results_format"],
         logs=tuple(logs),
+        captures=contract.get("captures", ""),
     )
 
 
```

Change `scripts/traceability.py`:

```diff
--- a/scripts/traceability.py
+++ b/scripts/traceability.py
@@ -274,6 +274,8 @@ def _files_in_git(repo: Path, key: str) -> List[str]:
 def _is_app_or_test_code(name: str, platform: Platform) -> bool:
     """Leave out what a run writes, notes such as CLAUDE.md, and hidden files."""
     written = (platform.results,) + platform.logs
+    if platform.captures:
+        written += (platform.captures,)
     if any(name == path or name.startswith(path.rstrip("/") + "/") for path in written):
         return False
     return not name.endswith(".md") and not any(part.startswith(".") for part in name.split("/"))
```

Change `skills/init/without-a-pack.md`:

```diff
--- a/skills/init/without-a-pack.md
+++ b/skills/init/without-a-pack.md
@@ -32,6 +32,7 @@ Decide the contract yourself, from how projects of this kind are laid out, and s
 | `results` | Where `run-tests.sh` leaves the outcomes. With `junit`, a folder: every `.xml` file under it is read. With `xcresult`, the JSON file that `xcrun xcresulttool get test-results tests` writes. |
 | `results_format` | `junit` or `xcresult`. |
 | `logs` | The full output of the build and of the test run, as a list of files. |
+| `captures` | Optional, and left out at init: the folder where `run-tests.sh` leaves one PNG per visual reference. `/multipla:feature` adds it, as `<key>/build/captures` or where this kind of project keeps its output, when a screen gets its first reference. |
 
 Every path is relative to the repository and stays inside the platform's folder. A backslash in `test_name` is written twice in JSON.
 
```

- [ ] **Step 4: Run the tests**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: `Ran 283 tests`, `OK`.

- [ ] **Step 5: Commit**

```bash
git add scripts/platforms.py scripts/traceability.py scripts/tests/test_platforms.py scripts/tests/test_traceability.py skills/init/without-a-pack.md
git commit -m "feat: an optional captures folder in the contract"
```

### Task 2: The packs take captures

**Files:**
- Create: `templates/ios/UITests/Capture.swift`, `templates/android/app/src/androidTest/java/__PACKAGE_PATH__/Capture.kt`
- Modify: `templates/ios/run-tests.sh`, `templates/android/run-tests.sh`, `templates/ios/CLAUDE.md`, `templates/android/CLAUDE.md`
- Test: `scripts/tests/test_templates.py`, and a real run on a simulator and an emulator

**Interfaces:**
- Consumes: the folders of Task 1.
- Produces: in Swift `inMode(_ mode: XCUIDevice.Appearance, _ steps:)` and `capture(_ reference: String) throws` on `XCTestCase`; in Kotlin `inMode(dark: Boolean, steps: () -> Unit)` and `capture(reference: String, scenario: ActivityScenario<*>)`. Both save `<reference>.png`. Task 6 names them in the agents.

What was measured, so that nobody has to find it again:

- iOS: the test runner in the simulator can write to a path of the Mac. `xcodebuild` hands it any variable whose name starts with `TEST_RUNNER_`, without the prefix. No export from the result bundle is needed.
- Android: the Gradle plugin already sets the instrumentation argument `additionalTestOutputDir` and copies what is written there to `app/build/outputs/connected_android_test_additional_output/`, in a folder named after the emulator, with spaces in its name.
- A picture taken as soon as an Android element is found shows the splash screen fading. Waiting for two equal pictures in a row removes that: after it, two runs gave identical files on both platforms.
- `cmd uimode night` needs Android 10 or later. The helper fails with a clear message on an older emulator.

- [ ] **Step 1: Write the failing test**

Change `scripts/tests/test_templates.py`:

```diff
--- a/scripts/tests/test_templates.py
+++ b/scripts/tests/test_templates.py
@@ -60,6 +60,20 @@ class PlatformTemplatesTest(unittest.TestCase):
                     self.assertNotIn("../%s/" % other, text, key)
 
 
+    def test_a_run_leaves_only_its_own_captures(self):
+        for key in s.PLATFORM_FIELDS:
+            root = s.TEMPLATES / key
+            script = (root / "run-tests.sh").read_text(encoding="utf-8")
+            cleaning = next(line for line in script.splitlines() if line.startswith("rm -rf"))
+            self.assertIn("build/captures", cleaning, key)
+            self.assertIn("mkdir -p build/captures", script, key)
+            helpers = [path for path in root.rglob("Capture.*") if path.is_file()]
+            self.assertEqual(len(helpers), 1, key)
+            conventions = (root / "CLAUDE.md").read_text(encoding="utf-8")
+            self.assertIn(helpers[0].name, conventions, key)
+            self.assertIn("`build/captures/`", conventions, key)
+
+
 class PlaceholdersTest(unittest.TestCase):
     def test_templates_use_only_known_placeholders(self):
         for path in sorted(s.TEMPLATES.rglob("*")):
```

- [ ] **Step 2: Run it to see it fail**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: FAIL, with these and no others: `test_a_run_leaves_only_its_own_captures`.

- [ ] **Step 3: Write the helpers**

Create `templates/ios/UITests/Capture.swift`:

```swift
import XCTest

/// Saves the pictures the visual references in `spec/ui` are compared with.
extension XCTestCase {
    /// Runs the steps of a scenario with the device in light or dark mode.
    @MainActor
    func inMode(_ mode: XCUIDevice.Appearance, _ steps: () throws -> Void) rethrows {
        XCUIDevice.shared.appearance = mode
        defer { XCUIDevice.shared.appearance = .light }
        try steps()
    }

    /// Saves what the app shows now as `<reference>.png`, without the status bar.
    @MainActor
    func capture(_ reference: String) throws {
        let folder = try XCTUnwrap(
            ProcessInfo.processInfo.environment["CAPTURES_DIR"], "run the tests with ./run-tests.sh")
        let screen = try stillScreen()
        let pixels = try XCTUnwrap(screen.cgImage)
        let bar = XCUIApplication(bundleIdentifier: "com.apple.springboard").statusBars.firstMatch
        let top = bar.exists ? Int((bar.frame.maxY * screen.scale).rounded()) : 0
        let app = CGRect(x: 0, y: top, width: pixels.width, height: pixels.height - top)
        let picture = try XCTUnwrap(pixels.cropping(to: app).flatMap { UIImage(cgImage: $0).pngData() })
        try picture.write(to: URL(fileURLWithPath: folder).appendingPathComponent(reference + ".png"))
    }

    /// The screen once it has stopped moving: two pictures in a row are the same.
    @MainActor
    private func stillScreen() throws -> UIImage {
        var last = XCUIScreen.main.screenshot()
        for _ in 0..<20 {
            RunLoop.current.run(until: Date().addingTimeInterval(0.25))
            let next = XCUIScreen.main.screenshot()
            if next.pngRepresentation == last.pngRepresentation { return next.image }
            last = next
        }
        throw NeverStill()
    }
}

private struct NeverStill: Error, CustomStringConvertible {
    let description = "the screen never stopped moving"
}
```

Create `templates/android/app/src/androidTest/java/__PACKAGE_PATH__/Capture.kt`:

```kotlin
package __APPLICATION_ID__

import android.graphics.Bitmap
import android.os.ParcelFileDescriptor
import android.os.SystemClock
import androidx.core.graphics.Insets
import androidx.core.view.ViewCompat
import androidx.core.view.WindowInsetsCompat
import androidx.test.core.app.ActivityScenario
import androidx.test.platform.app.InstrumentationRegistry
import java.io.File

// Saves the pictures the visual references in `spec/ui` are compared with.

private val instrumentation get() = InstrumentationRegistry.getInstrumentation()

private fun setNight(mode: String) {
    val command = instrumentation.uiAutomation.executeShellCommand("cmd uimode night $mode")
    val answer = ParcelFileDescriptor.AutoCloseInputStream(command).use { it.readBytes().decodeToString() }
    check("Night mode: $mode" in answer) { "this device cannot change to night mode $mode: $answer" }
}

/** Runs the steps of a scenario with the device in light or dark mode. Launch the activity inside. */
fun inMode(dark: Boolean, steps: () -> Unit) {
    setNight(if (dark) "yes" else "no")
    try {
        steps()
    } finally {
        setNight("no")
    }
}

/** Saves what the app shows now as `<reference>.png`, without the system bars. */
fun capture(reference: String, scenario: ActivityScenario<*>) {
    val folder = checkNotNull(InstrumentationRegistry.getArguments().getString("additionalTestOutputDir")) {
        "run the tests with ./run-tests.sh"
    }
    var bars = Insets.NONE
    scenario.onActivity { activity ->
        ViewCompat.getRootWindowInsets(activity.window.decorView)?.let {
            bars = it.getInsets(WindowInsetsCompat.Type.systemBars())
        }
    }
    val screen = stillScreen()
    val app = Bitmap.createBitmap(
        screen,
        bars.left,
        bars.top,
        screen.width - bars.left - bars.right,
        screen.height - bars.top - bars.bottom,
    )
    File(folder).mkdirs()
    File(folder, "$reference.png").outputStream().use { app.compress(Bitmap.CompressFormat.PNG, 100, it) }
}

/** The screen once it has stopped moving: two pictures in a row are the same. */
private fun stillScreen(): Bitmap {
    var last = instrumentation.uiAutomation.takeScreenshot()
    repeat(20) {
        instrumentation.waitForIdleSync()
        SystemClock.sleep(250)
        val next = instrumentation.uiAutomation.takeScreenshot()
        if (next.sameAs(last)) return next
        last = next
    }
    error("the screen never stopped moving")
}
```

- [ ] **Step 4: Leave the captures where the contract says**

Change `templates/ios/run-tests.sh`:

```diff
--- a/templates/ios/run-tests.sh
+++ b/templates/ios/run-tests.sh
@@ -1,13 +1,15 @@
 #!/bin/bash
-# Runs the iOS UI tests and leaves the outcomes in build/test-results.json.
+# Runs the iOS UI tests and leaves the outcomes in build/test-results.json and the
+# captures of the visual references in build/captures/.
 set -uo pipefail
 cd "$(dirname "$0")" || exit 2
-mkdir -p build
-rm -rf build/Test.xcresult build/test-results.json build/xcodebuild.log
+rm -rf build/Test.xcresult build/test-results.json build/xcodebuild.log build/captures
+mkdir -p build/captures
 
 xcodegen generate --quiet || exit 2
 
-xcodebuild test \
+# xcodebuild gives a TEST_RUNNER_ variable to the tests without its prefix.
+TEST_RUNNER_CAPTURES_DIR="$PWD/build/captures" xcodebuild test \
   -project "__APP_TARGET__.xcodeproj" \
   -scheme "__APP_TARGET__" \
   -destination "platform=iOS Simulator,name=__IOS_SIMULATOR__" \
```

Change `templates/android/run-tests.sh`:

```diff
--- a/templates/android/run-tests.sh
+++ b/templates/android/run-tests.sh
@@ -1,12 +1,14 @@
 #!/bin/bash
 # Runs the Android UI tests on an emulator. JUnit XML results end up in
-# app/build/outputs/androidTest-results/.
+# app/build/outputs/androidTest-results/, the captures of the visual references in
+# build/captures/.
 set -uo pipefail
 cd "$(dirname "$0")" || exit 2
 export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
 ADB="$ANDROID_HOME/platform-tools/adb"
-mkdir -p build
-rm -rf app/build/outputs/androidTest-results build/gradle-test.log
+CAPTURED=app/build/outputs/connected_android_test_additional_output
+rm -rf app/build/outputs/androidTest-results build/gradle-test.log "$CAPTURED" build/captures
+mkdir -p build/captures
 
 # An emulator that is listed in any state is running or still starting.
 EMULATOR_PID=""
@@ -50,5 +52,10 @@ export ANDROID_SERIAL="$SERIAL"
 ./gradlew connectedDebugAndroidTest > build/gradle-test.log 2>&1
 STATUS=$?
 
+# Gradle copies them from the emulator into a folder named after it.
+if [ -d "$CAPTURED" ]; then
+  find "$CAPTURED" -name '*.png' -exec cp {} build/captures/ \;
+fi
+
 tail -n 40 build/gradle-test.log
 exit $STATUS
```

Change `templates/ios/CLAUDE.md`:

```diff
--- a/templates/ios/CLAUDE.md
+++ b/templates/ios/CLAUDE.md
@@ -15,6 +15,9 @@ This folder is the iOS app of a multipla repository. The functional spec in
   `accessibilityIdentifier`.
 - Tests launch the app with the `-resetState` argument. The app must start
   with no data when it receives it.
+- A scenario with a `Reference:` line saves a picture with `capture("<reference>")`
+  from `UITests/Capture.swift`, and its steps run inside `inMode(.light)` or
+  `inMode(.dark)`. `./run-tests.sh` leaves the pictures in `build/captures/`.
 - Do not read the folder of any other platform.
 
 Add project-specific decisions below this line.
```

Change `templates/android/CLAUDE.md`:

```diff
--- a/templates/android/CLAUDE.md
+++ b/templates/android/CLAUDE.md
@@ -15,6 +15,10 @@ is built.
   `sc002_addItem`, annotated with `@Test`.
 - Every identifier written in backticks in the spec is a `Modifier.testTag`.
 - Every test starts from an app with no data.
+- A scenario with a `Reference:` line saves a picture with
+  `capture("<reference>", scenario)` from `Capture.kt`, and launches the activity
+  inside `inMode(dark = false)` or `inMode(dark = true)`. `./run-tests.sh` leaves
+  the pictures in `build/captures/`.
 - Do not read the folder of any other platform.
 
 Add project-specific decisions below this line.
```

- [ ] **Step 5: Run the unit tests**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: `Ran 284 tests`, `OK`.

- [ ] **Step 6: Prove it on a simulator and an emulator**

Work in an empty temporary folder, never in this repository. `PLUGIN` is the absolute path of this checkout. Use a simulator and an AVD this machine has: `xcrun simctl list devices available`, `"$HOME/Library/Android/sdk/emulator/emulator" -list-avds`.

```bash
PLUGIN=/absolute/path/of/this/checkout
cd "$(mktemp -d)" && git init -q .
cat > multipla.json <<'EOF'
{"name": "Probe Shots", "conversation_language": "en", "spec_language": "en", "platforms": {
  "ios": {"bundle_id": "com.example.probeshots", "min_os": "18.0", "simulator": "iPhone 17"},
  "android": {"application_id": "com.example.probeshots", "min_sdk": 26, "avd": "Pixel_9_API_36"}}}
EOF
python3 "$PLUGIN/scripts/scaffold.py" .
cat > ios/UITests/ShotUITests.swift <<'EOF'
import XCTest

final class ShotUITests: XCTestCase {
    @MainActor
    func test_SC002_dark() throws {
        try inMode(.dark) {
            let app = XCUIApplication()
            app.launchArguments = ["-resetState"]
            app.launch()
            XCTAssertTrue(app.staticTexts["app.root"].waitForExistence(timeout: 10))
            try capture("main.first.dark")
        }
    }
}
EOF
cat > android/app/src/androidTest/java/com/example/probeshots/ShotTest.kt <<'EOF'
package com.example.probeshots

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createEmptyComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.test.core.app.ActivityScenario
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class ShotTest {
    @get:Rule val composeRule = createEmptyComposeRule()

    @Test
    fun sc002_dark() = inMode(dark = true) {
        ActivityScenario.launch(MainActivity::class.java).use { scenario ->
            composeRule.onNodeWithTag("app.root").assertIsDisplayed()
            capture("main.first.dark", scenario)
        }
    }
}
EOF
cat >> spec/features/F-001-*.md <<'EOF'

### SC-002 In the dark
- Given: the device in dark mode
- When: I open the app
- Then: `app.root` is visible
- Reference: main.first.dark
EOF
mkdir -p spec/ui
cat > spec/ui/main.md <<'EOF'
# Main

The name of the app.

| Reference | Platforms | Device | Source |
|---|---|---|---|
| `main.first.dark` | all | 402 x 874 | reconstructed |
EOF
./ios/run-tests.sh > ios.out 2>&1 & ./android/run-tests.sh > android.out 2>&1 & wait
python3 "$PLUGIN/scripts/traceability.py" .
ls ios/build/captures android/build/captures
```

Expected: `Result: aligned`, and `main.first.dark.png` in both folders. Open both pictures: the app without the status bar, and on Android without the navigation bar. The iOS one is dark; the Android template has no dark theme, so there only its night mode setting is exercised. Then `"$HOME/Library/Android/sdk/platform-tools/adb" shell cmd uimode night` answers `Night mode: no`. Keep the folder: Task 4 uses it.

Stop only what this step started. An emulator that was already running stays running.

- [ ] **Step 7: Commit**

```bash
git add templates/ios templates/android scripts/tests/test_templates.py
git commit -m "feat: the packs save a capture of a screen"
```

### Task 3: Compare two captures

**Files:**
- Create: `scripts/pictures.py`
- Test: `scripts/tests/test_pictures.py`

**Interfaces:**
- Produces: `pictures.same(first: Path, second: Path) -> bool`, which never raises on a broken picture; `pictures.read(path: Path) -> Picture`; `pictures.PictureError`. The test module gives `png(width, height, pixel, kind=0, channels=3) -> bytes`, which Task 4 imports.

Measured with Python 3.9 on this machine: a capture of the iOS simulator is read in less than 0.01 s, one of the emulator in 0.24 s, and the slowest filter of the PNG format takes 2.8 s on a synthetic picture of the same size. Identical files are not decoded at all. No fallback is needed.

- [ ] **Step 1: Write the failing tests**

Create `scripts/tests/test_pictures.py`:

```python
from __future__ import annotations

import random
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import pictures  # noqa: E402


def _chunk(kind, body):
    return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))


def _filter(kind, row, above, step):
    out = bytearray()
    for i, value in enumerate(row):
        left = row[i - step] if i >= step else 0
        up = above[i]
        corner = above[i - step] if i >= step else 0
        if kind == 4:
            guess = left + up - corner
            nearest = min((left, up, corner), key=lambda c: abs(guess - c))
        else:
            nearest = (0, left, up, (left + up) >> 1)[kind]
        out.append((value - nearest) & 255)
    return bytes(out)


def png(width, height, pixel, kind=0, channels=3):
    """A PNG whose pixel (x, y) is what the function says, with one filter for every row."""
    rows, above = [], bytes(width * channels)
    for y in range(height):
        row = b"".join(bytes(pixel(x, y)) for x in range(width))
        rows.append(bytes([kind]) + _filter(kind, row, above, channels))
        above = row
    header = struct.pack(">IIBBBBB", width, height, 8, {3: 2, 4: 6}[channels], 0, 0, 0)
    return (
        b"\x89PNG\r\n\x1a\n"
        + _chunk(b"IHDR", header)
        + _chunk(b"IDAT", zlib.compress(b"".join(rows)))
        + _chunk(b"IEND", b"")
    )


def white(x, y):
    return (255, 255, 255)


class PicturesTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def file(self, name, data):
        path = self.root / name
        path.write_bytes(data)
        return path

    def test_every_row_filter_gives_the_same_pixels(self):
        noise = random.Random(1)
        colors = {(x, y): tuple(noise.randrange(256) for _ in range(4)) for x in range(9) for y in range(7)}
        expected = [b"".join(bytes(colors[x, y]) for x in range(9)) for y in range(7)]
        for kind in range(5):
            path = self.file("f.png", png(9, 7, lambda x, y: colors[x, y], kind, channels=4))
            self.assertEqual(pictures.read(path).rows, expected, kind)

    def test_the_same_picture_written_in_two_ways_is_the_same(self):
        first = self.file("a.png", png(200, 200, white, 0))
        second = self.file("b.png", png(200, 200, white, 4))
        self.assertTrue(pictures.same(first, second))

    def test_a_cursor_is_not_a_change_and_a_word_is(self):
        first = self.file("a.png", png(200, 200, white))
        # 8 pixels of 40000 are the tolerance.
        cursor = self.file("b.png", png(200, 200, lambda x, y: (0, 0, 0) if x == 5 and y < 8 else white(x, y)))
        word = self.file("c.png", png(200, 200, lambda x, y: (0, 0, 0) if x == 5 and y < 9 else white(x, y)))
        self.assertTrue(pictures.same(first, cursor))
        self.assertFalse(pictures.same(first, word))

    def test_a_shade_nobody_sees_is_not_a_change(self):
        first = self.file("a.png", png(20, 20, white))
        near = self.file("b.png", png(20, 20, lambda x, y: (239, 255, 255)))
        far = self.file("c.png", png(20, 20, lambda x, y: (238, 255, 255)))
        self.assertTrue(pictures.same(first, near))
        self.assertFalse(pictures.same(first, far))

    def test_another_size_is_a_change(self):
        first = self.file("a.png", png(20, 20, white))
        self.assertFalse(pictures.same(first, self.file("b.png", png(20, 21, white))))

    def test_what_cannot_be_read_is_never_the_same_unless_identical(self):
        good = self.file("a.png", png(20, 20, white))
        data = png(20, 20, lambda x, y: (0, 0, 0))
        for name, content in [("text", b"not a picture"), ("cut", data[:50]), ("empty", b"")]:
            broken = self.file(name + ".png", content)
            with self.assertRaises(pictures.PictureError, msg=name):
                pictures.read(broken)
            self.assertFalse(pictures.same(good, broken), name)
            self.assertTrue(pictures.same(broken, self.file("copy.png", content)), name)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: FAIL, with these and no others: the module `test_pictures`, with `No module named 'pictures'`.

- [ ] **Step 3: Write the module**

Create `scripts/pictures.py`:

```python
"""Tells whether two pictures of the same screen show the same thing.

Only for two captures of one platform on one device: they are drawn by the same code,
so what changed on the screen is what changed in the picture. A capture and a picture
of another app differ everywhere, and are for a person to compare.

PNG only, with the standard library only.
"""
from __future__ import annotations

import struct
import zlib
from pathlib import Path
from typing import List, NamedTuple

# How far a color may move, out of 255, before a pixel counts as different.
COLOR_STEP = 16
# The share of different pixels under which two pictures show the same thing: enough for
# a text cursor, too little for an icon or a word.
TOLERANCE = 0.0002

_CHANNELS = {0: 1, 2: 3, 4: 2, 6: 4}


class PictureError(Exception):
    """The file is not a PNG this module can read."""


class Picture(NamedTuple):
    width: int
    height: int
    channels: int
    # One row of samples per line, one byte per sample.
    rows: List[bytes]


def _undo_filter(kind: int, row: bytearray, above: bytes, step: int) -> bytearray:
    size = len(row)
    if kind == 0:
        return row
    if kind == 1:
        for channel in range(step):
            left = 0
            for i in range(channel, size, step):
                left = row[i] = (row[i] + left) & 255
        return row
    if kind == 2:
        return bytearray([(value + up) & 255 for value, up in zip(row, above)])
    if kind == 3:
        for i in range(size):
            left = row[i - step] if i >= step else 0
            row[i] = (row[i] + ((left + above[i]) >> 1)) & 255
        return row
    if kind == 4:
        for i in range(size):
            left = row[i - step] if i >= step else 0
            corner = above[i - step] if i >= step else 0
            up = above[i]
            guess = left + up - corner
            to_left, to_up, to_corner = abs(guess - left), abs(guess - up), abs(guess - corner)
            if to_left <= to_up and to_left <= to_corner:
                nearest = left
            elif to_up <= to_corner:
                nearest = up
            else:
                nearest = corner
            row[i] = (row[i] + nearest) & 255
        return row
    raise PictureError("unknown row filter %d" % kind)


def read(path: Path) -> Picture:
    data = path.read_bytes()
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise PictureError("%s is not a PNG image" % path)
    try:
        header = None
        packed = []
        position = 8
        while position < len(data):
            size, kind = struct.unpack(">I4s", data[position : position + 8])
            body = data[position + 8 : position + 8 + size]
            position += 12 + size
            if kind == b"IHDR":
                header = struct.unpack(">IIBBBBB", body)
            elif kind == b"IDAT":
                packed.append(body)
        if header is None:
            raise PictureError("%s has no header" % path)
        width, height, depth, color, _, _, interlaced = header
        if color not in _CHANNELS or depth not in (8, 16) or interlaced:
            raise PictureError("%s is a kind of PNG that is not supported" % path)
        channels = _CHANNELS[color]
        step = channels * depth // 8
        stride = width * step
        raw = zlib.decompress(b"".join(packed))
        if len(raw) != height * (stride + 1):
            raise PictureError("%s is incomplete" % path)
    except (struct.error, zlib.error) as error:
        raise PictureError("%s cannot be read: %s" % (path, error))
    rows = []
    above = bytes(stride)
    for y in range(height):
        start = y * (stride + 1)
        row = _undo_filter(raw[start], bytearray(raw[start + 1 : start + 1 + stride]), above, step)
        above = bytes(row)
        # With 16 bits per sample the first byte of each two is enough.
        rows.append(above[::2] if depth == 16 else above)
    return Picture(width, height, channels, rows)


def same(first: Path, second: Path) -> bool:
    """Whether two captures show the same thing. When one cannot be read, they do not."""
    if first.read_bytes() == second.read_bytes():
        return True
    try:
        a, b = read(first), read(second)
    except PictureError:
        return False
    if a[:3] != b[:3]:
        return False
    allowed = a.width * a.height * TOLERANCE
    different = 0
    for row, other in zip(a.rows, b.rows):
        if row == other:
            continue
        moved = [abs(value - against) > COLOR_STEP for value, against in zip(row, other)]
        different += sum(
            any(moved[i : i + a.channels]) for i in range(0, len(moved), a.channels)
        )
        if different > allowed:
            return False
    return True
```

- [ ] **Step 4: Run the tests**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: `Ran 290 tests`, `OK`.

- [ ] **Step 5: Commit**

```bash
git add scripts/pictures.py scripts/tests/test_pictures.py
git commit -m "feat: tell whether two captures show the same thing"
```

### Task 4: References, states and approvals

**Files:**
- Create: `scripts/visuals.py`
- Test: `scripts/tests/test_visuals.py`

**Interfaces:**
- Consumes: `Platform.captures` (Task 1), `pictures.same` (Task 3), and from `traceability`: `parse_scenarios`, `applies`, `changed_since_the_run`, `read_source`.
- Produces: the command `visuals.py [repo] [--approve PLATFORM REFERENCE...] [--note PLATFORM REFERENCE TEXT] [--supersede REFERENCE...]`, with exit codes 0, 1 and 2. The skills of Task 7 use its labels and the lines under `To review`, which give the files the reviewer of Task 5 needs. It writes `trace/ui/approved.json`, `trace/ui/<platform key>/<reference>.png`, and the uncommitted `trace/ui/review.html` and `trace/ui/notes.json`.

The `- Reference:` line stays in the text `traceability.py` follows: adding it to a scenario makes its cell `outdated`, which is right, because the test has to save a capture it did not save before.

- [ ] **Step 1: Write the failing tests**

Create `scripts/tests/test_visuals.py`:

```python
from __future__ import annotations

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import visuals as v  # noqa: E402
from test_pictures import png  # noqa: E402

CONFIG = {
    "name": "Shop",
    "conversation_language": "it",
    "spec_language": "en",
    "platforms": {
        "ios": {"bundle_id": "com.example.shop", "min_os": "18.0", "simulator": "iPhone 17"},
        "android": {"application_id": "com.example.shop", "min_sdk": 26, "avd": "Pixel_9_API_36"},
    },
}
FEATURE = """# F-001 Cart

### SC-001 The app launches
- Then: `app.root` is visible

### SC-002 The cart lists what I added
- Given: "Milk" in the cart
- When: I open `cart`
- Then: `cart.items` contains "Milk"
- Reference: cart.full.light
"""
LAYOUT = """# Cart

The title is at the top and stays there. The list scrolls.

| Reference | Platforms | Device | Source |
|---|---|---|---|
| `cart.full.light` | all | 393 x 852 | captured |
"""
TOKENS = '{"name": "Shop"}\n'


def picture(shade):
    return png(20, 20, lambda x, y: (shade, shade, shade))


WHITE, GREY, BLACK = picture(255), picture(128), picture(0)


class VisualsTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.repo = Path(folder.name).resolve()
        self.write("multipla.json", json.dumps(CONFIG))
        self.write("spec/features/F-001-cart.md", FEATURE)
        self.write("spec/brand/tokens.json", TOKENS)

    def write(self, name, content):
        path = self.repo / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def with_references(self, layout=LAYOUT, picture=WHITE):
        self.write("spec/ui/cart.md", layout)
        if picture is not None:
            self.write("spec/ui/cart/full.light.png", picture)

    def capture(self, key, content=GREY, name="cart.full.light"):
        return self.write("%s/build/captures/%s.png" % (key, name), content)

    def run_script(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = v.main([str(self.repo)] + list(arguments))
        self.err = err.getvalue()
        return code, out.getvalue()

    def statuses(self, name="cart.full.light"):
        state = v.build_state(self.repo)
        return {p.key: state.cells[name, p.key].status for p in state.platforms}

    def approve_everywhere(self):
        self.capture("ios")
        self.capture("android")
        code, _ = self.run_script(
            "--approve", "ios", "cart.full.light", "--approve", "android", "cart.full.light"
        )
        self.assertEqual(code, 0, self.err)

    def broken(self, *fragments):
        code, out = self.run_script()
        self.assertEqual(code, 2, out)
        for fragment in fragments:
            self.assertIn(fragment, self.err)


class StatesTest(VisualsTest):
    def test_a_repository_without_references_has_nothing_to_approve(self):
        code, out = self.run_script()
        self.assertEqual(code, 0)
        self.assertIn("no visual references", out)
        self.assertFalse((self.repo / "trace").exists())

    def test_a_reference_is_missing_until_a_run_leaves_its_capture(self):
        self.with_references()
        self.capture("ios")
        self.assertEqual(self.statuses(), {"ios": v.TO_REVIEW, "android": v.MISSING})
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("| `cart.full.light` | to review | missing |", out)
        self.assertIn("- Android, `cart.full.light`: the last test run left no capture", out)

    def test_a_reference_no_scenario_names_is_missing(self):
        self.with_references()
        self.write("spec/features/F-001-cart.md", FEATURE.replace("- Reference: cart.full.light\n", ""))
        self.capture("ios")
        self.assertEqual(self.statuses()["ios"], v.MISSING)
        self.assertIn("no scenario of this platform names it", self.run_script()[1])

    def test_a_capture_older_than_the_code_does_not_count(self):
        self.with_references()
        self.capture("ios")
        self.write("ios/build/test-results.json", '{"testNodes": []}')
        test = self.write("ios/UITests/CartUITests.swift", "func test_SC002_cart() {}")
        os.utime(str(self.repo / "ios/build/test-results.json"), (1, 1))
        self.assertEqual(self.statuses()["ios"], v.MISSING)
        self.assertIn("older than " + test.relative_to(self.repo).as_posix(), self.run_script()[1])

    def test_a_reference_for_one_platform_does_not_apply_to_the_other(self):
        self.with_references(LAYOUT.replace("| all |", "| ios |"))
        self.capture("ios")
        self.assertEqual(self.statuses(), {"ios": v.TO_REVIEW, "android": v.NOT_APPLICABLE})

    def test_a_contract_without_captures_leaves_the_reference_missing(self):
        config = json.loads(json.dumps(CONFIG))
        config["platforms"] = {"cli": {"label": "Terminal", "built_with": "Python", "contract": {
            "tests": "cli/tests/*.py", "test_name": r"def (test_\w+)", "results": "cli/build/results",
            "results_format": "junit", "logs": ["cli/build/test.log"]}}}
        self.write("multipla.json", json.dumps(config))
        self.with_references()
        self.assertEqual(self.statuses(), {"cli": v.MISSING})
        self.assertIn("names no captures folder", self.run_script()[1])
        config["platforms"]["cli"]["contract"]["captures"] = "cli/build/captures"
        self.write("multipla.json", json.dumps(config))
        self.capture("cli")
        self.assertEqual(self.statuses(), {"cli": v.TO_REVIEW})

    def test_the_labels_follow_the_spec_language(self):
        self.write("multipla.json", json.dumps(dict(CONFIG, spec_language="it")))
        self.write("spec/features/F-001-cart.md", FEATURE.replace("- Reference:", "- Riferimento:"))
        self.with_references()
        self.capture("ios")
        self.assertIn("| `cart.full.light` | da rivedere | manca |", self.run_script()[1])


class ApprovalTest(VisualsTest):
    def test_an_approved_capture_is_kept_with_its_record(self):
        self.with_references()
        self.approve_everywhere()
        self.assertEqual((self.repo / "trace/ui/ios/cart.full.light.png").read_bytes(), GREY)
        records = json.loads((self.repo / "trace/ui/approved.json").read_text())
        self.assertEqual(sorted(records["cart.full.light"]), ["android", "ios"])
        self.assertEqual(self.run_script()[0], 0)

    def test_an_approval_lapses_when_the_screen_changes(self):
        self.with_references()
        self.approve_everywhere()
        self.capture("ios", BLACK)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.APPROVED})

    def test_an_approval_lapses_when_what_it_was_given_for_changes(self):
        for name, content in [
            ("spec/ui/cart.md", LAYOUT.replace("stays there", "scrolls away")),
            ("spec/ui/cart/full.light.png", BLACK),
            ("spec/brand/tokens.json", '{"name": "Store"}'),
        ]:
            self.with_references()
            self.write("spec/brand/tokens.json", TOKENS)
            self.approve_everywhere()
            self.write(name, content)
            self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED}, name)

    def test_an_approval_survives_another_row_in_the_table(self):
        self.with_references()
        self.approve_everywhere()
        self.write("spec/ui/cart.md", LAYOUT + "| `cart.empty.light` | all | 393 x 852 | captured |\n")
        self.write("spec/ui/cart/empty.light.png", WHITE)
        self.assertEqual(self.statuses(), {"ios": v.APPROVED, "android": v.APPROVED})

    def test_nothing_is_approved_without_a_capture(self):
        self.with_references()
        code, _ = self.run_script("--approve", "ios", "cart.full.light")
        self.assertEqual(code, 1)
        self.assertIn("cart.full.light on ios was not approved", self.err)
        self.assertFalse((self.repo / "trace/ui/ios").exists())

    def test_a_wrong_name_is_refused_before_anything_is_recorded(self):
        self.with_references()
        self.capture("ios")
        for arguments in (["web", "cart.full.light"], ["ios", "cart.full.dark"], ["ios"]):
            code, _ = self.run_script("--approve", "ios", "cart.full.light", "--approve", *arguments)
            self.assertEqual(code, 2, arguments)
            self.assertFalse((self.repo / v.RECORDS).exists(), arguments)

    def test_a_broken_record_is_reported(self):
        self.with_references()
        for content in ("{", "[]", '{"cart.full.light": "ios"}'):
            self.write("trace/ui/approved.json", content)
            self.broken("trace/ui/approved.json")


class PageTest(VisualsTest):
    def page(self):
        self.run_script()
        return (self.repo / v.PAGE).read_text(encoding="utf-8")

    def test_the_page_shows_the_pairs_to_review_side_by_side(self):
        self.with_references()
        self.capture("ios")
        page = self.page()
        self.assertIn('src="../../spec/ui/cart/full.light.png"', page)
        self.assertIn('src="../../ios/build/captures/cart.full.light.png"', page)
        self.assertNotIn("android/build", page)
        self.assertIn("review.html", (self.repo / "trace/ui/.gitignore").read_text().split())

    def test_the_page_goes_away_when_nothing_is_left_to_review(self):
        self.with_references()
        self.capture("ios")
        self.page()
        self.approve_everywhere()
        self.assertFalse((self.repo / v.PAGE).exists())

    def test_a_difference_is_shown_until_the_capture_changes(self):
        self.with_references()
        self.capture("ios")
        for _ in range(2):
            self.run_script("--note", "ios", "cart.full.light", "the title is <bold>")
        self.assertEqual(self.page().count("the title is &lt;bold&gt;"), 1)
        self.capture("ios", BLACK)
        self.assertNotIn("the title is", self.page())

    def test_a_reconstructed_reference_is_shown_with_its_layout(self):
        self.with_references(LAYOUT.replace("captured", "reconstructed"), picture=None)
        self.capture("ios")
        self.assertIn("reference none, capture `ios/build/captures/", self.run_script()[1])
        page = self.page()
        self.assertIn("There is no picture of this one", page)
        self.assertIn("The title is at the top and stays there.", page)


class SupersedeTest(VisualsTest):
    def test_the_approved_look_becomes_the_reference_of_its_platform_only(self):
        self.with_references()
        self.approve_everywhere()
        code, _ = self.run_script("--supersede", "cart.full.light")
        self.assertEqual(code, 1, self.err)
        text = (self.repo / "spec/ui/cart.md").read_text(encoding="utf-8")
        self.assertIn("| `cart.full.light` | all | 393 x 852 | superseded |", text)
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})
        self.capture("ios", BLACK)
        self.run_script("--approve", "ios", "cart.full.light")
        self.assertEqual((self.repo / "spec/ui/cart/full.light.ios.png").read_bytes(), BLACK)
        self.assertFalse((self.repo / "spec/ui/cart/full.light.android.png").exists())
        self.assertEqual(self.statuses(), {"ios": v.APPROVED, "android": v.CHANGED})

    def test_superseding_again_drops_the_look_of_every_platform(self):
        self.with_references(LAYOUT.replace("captured", "superseded"))
        self.approve_everywhere()
        self.assertTrue((self.repo / "spec/ui/cart/full.light.ios.png").is_file())
        self.run_script("--supersede", "cart.full.light")
        self.assertFalse((self.repo / "spec/ui/cart/full.light.ios.png").exists())
        self.assertEqual(self.statuses(), {"ios": v.CHANGED, "android": v.CHANGED})


class BrokenReferencesTest(VisualsTest):
    def test_a_row_that_cannot_be_understood_is_reported(self):
        for old, new, fragment in [
            ("cart.full.light", "cart.full", "<screen>.<state>.<light or dark>"),
            ("cart.full.light", "basket.full.light", "belongs in basket.md"),
            ("captured", "drawn", "the source of cart.full.light"),
            ("| all |", "| web |", "platforms of this app"),
            ("| all |", "|  |", "platforms of this app"),
        ]:
            self.with_references(LAYOUT.replace(old, new))
            self.broken(fragment)

    def test_a_reference_written_twice_is_reported(self):
        self.with_references(LAYOUT + LAYOUT.splitlines()[-1] + "\n")
        self.broken("cart.full.light is there twice")

    def test_a_captured_reference_needs_its_picture(self):
        self.with_references(picture=None)
        self.broken("cart.full.light has no picture: spec/ui/cart/full.light.png")

    def test_each_platform_can_have_a_picture_of_its_own(self):
        self.with_references(picture=None)
        self.write("spec/ui/cart/full.light.ios.png", WHITE)
        self.broken("cart.full.light has no picture")
        self.write("spec/ui/cart/full.light.android.png", BLACK)
        self.capture("android")
        self.assertIn("reference `spec/ui/cart/full.light.android.png`", self.run_script()[1])

    def test_a_picture_without_a_reference_is_reported(self):
        self.with_references()
        self.write("spec/ui/cart/ful.dark.png", WHITE)
        self.broken("spec/ui/cart/ful.dark.png belongs to no reference")

    def test_a_scenario_that_names_an_unknown_reference_is_reported(self):
        self.with_references()
        self.write("spec/features/F-001-cart.md", FEATURE + "- Reference: cart.empty.light\n")
        self.broken("SC-002 names an unknown reference: cart.empty.light")


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: FAIL, with these and no others: the module `test_visuals`, with `No module named 'visuals'`.

- [ ] **Step 3: Write the script**

Create `scripts/visuals.py`:

```python
#!/usr/bin/env python3
"""The look of the screens: visual references, captures and approvals.

A reference is a picture of how a screen must look, in spec/ui. A capture is what a
platform showed in its last test run. This script pairs them, says which pairs the
user has not approved yet, and records an approval. It never judges a capture against
a picture of another app: a reviewer lists the differences and the user decides.

    visuals.py [repo]                                  the state of every reference
    visuals.py [repo] --note <platform> <ref> <text>   a difference, for the review page
    visuals.py [repo] --approve <platform> <ref>...    the user approved these captures
    visuals.py [repo] --supersede <ref>...             the look of these is about to change

It exits with 0 when every reference is approved on every platform it applies to, or
when there is none, 1 when one is not, 2 when the references cannot be read.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple
from urllib.parse import quote

import pictures
import platforms as catalog
import traceability as trace
from platforms import Platform

APPROVED = "approved"
TO_REVIEW = "to_review"
CHANGED = "changed"
MISSING = "missing"
NOT_APPLICABLE = "n/a"

CAPTURED = "captured"
RECONSTRUCTED = "reconstructed"
SUPERSEDED = "superseded"
SOURCES = (CAPTURED, RECONSTRUCTED, SUPERSEDED)

UI = "spec/ui"
TOKENS = "spec/brand/tokens.json"
TRACE = "trace/ui"
RECORDS = TRACE + "/approved.json"
NOTES = TRACE + "/notes.json"
PAGE = TRACE + "/review.html"

NAME = re.compile(r"([a-z][a-z0-9-]*)\.([a-z][a-z0-9-]*)\.(light|dark)")
# A row of the table of references: the only rows whose first cell is in backticks.
ROW = re.compile(r"^\s*\|\s*`([^`]*)`\s*\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")
REFERENCE_LINE = re.compile(r"^\s*-\s*(?:Riferimento|Reference)\s*:\s*(.+?)\s*$", re.IGNORECASE)

VisualError = catalog.RepositoryError


@dataclass
class Reference:
    name: str
    screen: str
    # The path of its picture without what comes after the mode: spec/ui/cart/full.light
    stem: Path
    page: Path
    layout: str
    source: str
    platforms: Optional[Set[str]] = None

    def applies(self, key: str) -> bool:
        return self.platforms is None or key in self.platforms

    def own_picture(self, key: str) -> Path:
        return self.stem.with_name("%s.%s.png" % (self.stem.name, key))

    @property
    def shared_picture(self) -> Path:
        return self.stem.with_name(self.stem.name + ".png")

    def picture(self, key: str) -> Optional[Path]:
        """What this reference looks like on a platform, or None when only words say it."""
        if self.own_picture(key).is_file():
            return self.own_picture(key)
        return self.shared_picture if self.source == CAPTURED else None


@dataclass
class Cell:
    status: str
    reason: str = ""


@dataclass
class State:
    platforms: List[Platform]
    references: List[Reference]
    cells: Dict[Tuple[str, str], Cell] = field(default_factory=dict)
    # What --approve asked for and could not be recorded.
    refused: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(cell.status in (APPROVED, NOT_APPLICABLE) for cell in self.cells.values())


def read_references(repo: Path, platforms: List[Platform]) -> List[Reference]:
    """Every row of the tables of references, in the order of the files."""
    known = set(catalog.BY_KEY) | {platform.key for platform in platforms}
    active = {platform.key for platform in platforms}
    references: Dict[str, Reference] = {}
    base = repo / UI
    for page in sorted(base.glob("*.md")):
        lines = trace.read_source(page).splitlines()
        layout = "\n".join(line for line in lines if not line.lstrip().startswith("|"))
        for line in lines:
            row = ROW.match(line)
            if not row:
                continue
            name, where, _, source = (cell.strip() for cell in row.groups())
            parts = NAME.fullmatch(name)
            if not parts:
                raise VisualError(
                    "%s: a reference is named <screen>.<state>.<light or dark>: %r" % (page.name, name)
                )
            if parts.group(1) != page.stem:
                raise VisualError("%s: %s belongs in %s.md" % (page.name, name, parts.group(1)))
            if name in references:
                raise VisualError("%s: %s is there twice" % (page.name, name))
            if source not in SOURCES:
                raise VisualError(
                    "%s: the source of %s must be one of %s: %r"
                    % (page.name, name, ", ".join(SOURCES), source)
                )
            restriction = None
            if where != "all":
                restriction = {part.strip() for part in where.split(",") if part.strip()}
                unknown = sorted(restriction - known)
                if unknown or not restriction & active:
                    raise VisualError(
                        "%s: %s must apply to 'all' or to platforms of this app: %r"
                        % (page.name, name, where)
                    )
            references[name] = Reference(
                name=name,
                screen=page.stem,
                stem=base / page.stem / ("%s.%s" % parts.group(2, 3)),
                page=page,
                layout=layout,
                source=source,
                platforms=restriction,
            )
    check_pictures(repo, references.values(), platforms)
    return list(references.values())


def check_pictures(
    repo: Path, references: Iterable[Reference], platforms: List[Platform]
) -> None:
    """A captured reference has its picture, and every picture has its reference."""
    expected = set()
    for reference in references:
        expected.add(reference.shared_picture)
        for platform in platforms:
            expected.add(reference.own_picture(platform.key))
            if not reference.applies(platform.key):
                continue
            picture = reference.picture(platform.key)
            if picture is not None and not picture.is_file():
                raise VisualError(
                    "%s has no picture: %s" % (reference.name, picture.relative_to(repo).as_posix())
                )
    for picture in sorted((repo / UI).glob("*/*")):
        if picture.is_file() and not picture.name.startswith(".") and picture not in expected:
            raise VisualError(
                "%s belongs to no reference" % picture.relative_to(repo).as_posix()
            )


def scenarios_by_reference(
    repo: Path, references: List[Reference]
) -> Dict[str, List[trace.Scenario]]:
    known: Dict[str, List[trace.Scenario]] = {reference.name: [] for reference in references}
    for scenario in trace.parse_scenarios(repo):
        for line in scenario.text:
            match = REFERENCE_LINE.match(line)
            if not match:
                continue
            for name in (part.strip().strip("`") for part in match.group(1).split(",")):
                if name not in known:
                    raise VisualError("%s names an unknown reference: %s" % (scenario.id, name))
                known[name].append(scenario)
    return known


def basis(repo: Path, reference: Reference, key: str) -> str:
    """Identifies what a capture was approved against: picture, layout and tokens."""
    digest = hashlib.sha256()
    picture = reference.picture(key)
    tokens = repo / TOKENS
    words = "\n".join(
        " ".join(line.split()) for line in reference.layout.splitlines() if line.strip()
    )
    for part in (
        picture.read_bytes() if picture else b"",
        words.encode("utf-8"),
        tokens.read_bytes() if tokens.is_file() else b"",
    ):
        digest.update(hashlib.sha256(part).digest())
    return digest.hexdigest()[:16]


def read_json(repo: Path, name: str) -> dict:
    path = repo / name
    if not path.is_file():
        return {}
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise VisualError("%s is not valid JSON: %s" % (name, error))
    if not isinstance(content, dict) or not all(isinstance(v, dict) for v in content.values()):
        raise VisualError("%s must map each reference to its platforms" % name)
    return content


def write_json(repo: Path, name: str, content: dict) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def capture_of(repo: Path, platform: Platform, name: str) -> Path:
    return repo / platform.captures / (name + ".png")


def approved_picture(repo: Path, key: str, name: str) -> Path:
    return repo / TRACE / key / (name + ".png")


def look(
    repo: Path,
    reference: Reference,
    platform: Platform,
    shown: bool,
    old_run: Optional[str],
    record: Optional[str],
) -> Cell:
    """The state of one reference on one platform it applies to."""
    if not shown:
        return Cell(MISSING, "no scenario of this platform names it")
    if not platform.captures:
        return Cell(MISSING, "the contract of this platform names no captures folder")
    capture = capture_of(repo, platform, reference.name)
    if not capture.is_file():
        return Cell(MISSING, "the last test run left no capture")
    if old_run:
        return Cell(MISSING, "the last test run is older than %s" % old_run)
    approved = approved_picture(repo, platform.key, reference.name)
    if record is None or not approved.is_file():
        return Cell(TO_REVIEW)
    if record != basis(repo, reference, platform.key):
        return Cell(CHANGED, "the picture, the layout or the tokens changed after the approval")
    if not pictures.same(approved, capture):
        return Cell(CHANGED, "the screen looks different from the approved one")
    return Cell(APPROVED)


def build_state(repo: Path) -> State:
    platforms = catalog.active_platforms(catalog.load_config(repo))
    state = State(platforms, read_references(repo, platforms))
    if not state.references:
        return state
    scenarios = scenarios_by_reference(repo, state.references)
    records = read_json(repo, RECORDS)
    for platform in platforms:
        old_run = trace.changed_since_the_run(repo, platform)
        for reference in state.references:
            cell = Cell(NOT_APPLICABLE)
            if reference.applies(platform.key):
                shown = any(trace.applies(s, platform.key) for s in scenarios[reference.name])
                record = records.get(reference.name, {}).get(platform.key)
                cell = look(repo, reference, platform, shown, old_run, record)
            state.cells[reference.name, platform.key] = cell
    return state


def find(state: State, key: str, name: str, option: str) -> Tuple[Platform, Reference]:
    platform = next((p for p in state.platforms if p.key == key), None)
    if platform is None:
        raise VisualError("%s: %s is not a platform of this app" % (option, key))
    reference = next((r for r in state.references if r.name == name), None)
    if reference is None or not reference.applies(key):
        raise VisualError("%s: %s is not a reference of %s" % (option, name, key))
    return platform, reference


def approve(repo: Path, state: State, pairs: Iterable[Tuple[str, str]]) -> List[str]:
    """Record the captures the user approved. Returns what could not be recorded."""
    refused = []
    found = [find(state, key, name, "--approve") for key, name in pairs]
    records = read_json(repo, RECORDS)
    for platform, reference in found:
        key, name = platform.key, reference.name
        cell = state.cells[name, key]
        if cell.status == MISSING:
            refused.append("%s on %s was not approved: %s" % (name, key, cell.reason))
            continue
        capture = capture_of(repo, platform, name)
        approved = approved_picture(repo, key, name)
        approved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(capture), str(approved))
        if reference.source == SUPERSEDED:
            # The old app no longer says how this screen looks: from now on the app does.
            reference.stem.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(capture), str(reference.own_picture(key)))
        records.setdefault(name, {})[key] = basis(repo, reference, key)
    write_json(repo, RECORDS, records)
    return refused


def note(repo: Path, state: State, key: str, name: str, text: str) -> None:
    """Keep a difference for the review page, for as long as the capture stays the same."""
    platform, reference = find(state, key, name, "--note")
    capture = capture_of(repo, platform, name)
    if not platform.captures or not capture.is_file():
        raise VisualError("--note: there is no capture of %s on %s" % (name, key))
    digest = hashlib.sha256(capture.read_bytes()).hexdigest()[:16]
    notes = read_json(repo, NOTES)
    kept = notes.setdefault(name, {}).get(key, {})
    if kept.get("capture") != digest:
        kept = {"capture": digest, "notes": []}
    if text not in kept["notes"]:
        kept["notes"].append(text)
    notes[name][key] = kept
    write_json(repo, NOTES, notes)


def supersede(repo: Path, state: State, names: Iterable[str]) -> None:
    """The look of these references is about to change: their pictures no longer hold."""
    for name in names:
        reference = next((r for r in state.references if r.name == name), None)
        if reference is None:
            raise VisualError("--supersede: %s is not a reference" % name)
        lines = reference.page.read_text(encoding="utf-8").splitlines(keepends=True)
        for index, line in enumerate(lines):
            row = ROW.match(line)
            if row and row.group(1).strip() == name:
                start, end = row.span(4)
                lines[index] = "%s %s %s" % (line[:start], SUPERSEDED, line[end:])
        reference.page.write_text("".join(lines), encoding="utf-8")
        for platform in state.platforms:
            own = reference.own_picture(platform.key)
            if own.is_file():
                own.unlink()


LABELS = {
    "en": {
        "title": "Look of the screens",
        "reference": "Reference",
        APPROVED: "approved",
        TO_REVIEW: "to review",
        CHANGED: "changed",
        MISSING: "missing",
        NOT_APPLICABLE: "not applicable",
        "reasons": "Why",
        "pairs": "To review",
        "none": "This app has no visual references.",
        "aligned": "Result: every look is approved",
        "misaligned": "Result: not every look is approved",
        "wanted": "Reference",
        "shown": "This platform",
        "words": "There is no picture of this one: the layout below says how it must look.",
    },
    "it": {
        "title": "Aspetto delle schermate",
        "reference": "Riferimento",
        APPROVED: "approvato",
        TO_REVIEW: "da rivedere",
        CHANGED: "cambiato",
        MISSING: "manca",
        NOT_APPLICABLE: "non applicabile",
        "reasons": "Perché",
        "pairs": "Da rivedere",
        "none": "Questa app non ha riferimenti visivi.",
        "aligned": "Risultato: ogni aspetto è approvato",
        "misaligned": "Risultato: non ogni aspetto è approvato",
        "wanted": "Riferimento",
        "shown": "Questa piattaforma",
        "words": "Di questo non c'è un'immagine: la disposizione qui sotto dice come deve apparire.",
    },
}


def pairs_to_review(state: State) -> List[Tuple[Platform, Reference]]:
    return [
        (platform, reference)
        for platform in state.platforms
        for reference in state.references
        if state.cells[reference.name, platform.key].status in (TO_REVIEW, CHANGED)
    ]


def render(repo: Path, state: State, language: str) -> str:
    labels = LABELS.get(language, LABELS["en"])
    if not state.references:
        return labels["none"] + "\n"
    lines = ["# " + labels["title"], ""]
    lines.append(
        "| " + " | ".join([labels["reference"]] + [p.label for p in state.platforms]) + " |"
    )
    lines.append("|" + "---|" * (len(state.platforms) + 1))
    reasons = []
    for reference in state.references:
        cells = [state.cells[reference.name, p.key] for p in state.platforms]
        lines.append(
            "| " + " | ".join(["`%s`" % reference.name] + [labels[c.status] for c in cells]) + " |"
        )
        for platform, cell in zip(state.platforms, cells):
            if cell.reason:
                reasons.append("- %s, `%s`: %s" % (platform.label, reference.name, cell.reason))
    if reasons:
        lines += ["", "## " + labels["reasons"]] + reasons
    pairs = pairs_to_review(state)
    if pairs:
        lines += ["", "## " + labels["pairs"]]
        for platform, reference in pairs:
            picture = reference.picture(platform.key)
            lines.append(
                "- `%s` `%s`: reference %s, capture `%s`, layout `%s`"
                % (
                    platform.key,
                    reference.name,
                    "`%s`" % picture.relative_to(repo).as_posix() if picture else "none",
                    capture_of(repo, platform, reference.name).relative_to(repo).as_posix(),
                    reference.page.relative_to(repo).as_posix(),
                )
            )
        lines += ["", "Page: `%s`" % PAGE]
    lines += ["", "**%s**" % labels["aligned" if state.ok else "misaligned"], ""]
    return "\n".join(lines)


STYLE = """
body { font: 16px system-ui, sans-serif; margin: 2rem; color-scheme: light dark; }
section { margin-bottom: 3rem; }
.pair { display: flex; gap: 2rem; flex-wrap: wrap; align-items: flex-start; }
figure { margin: 0; }
img { width: 320px; max-width: 100%; border: 1px solid #8888; }
figcaption { margin-bottom: .5rem; font-weight: 600; }
pre { white-space: pre-wrap; max-width: 60rem; }
"""


def render_page(repo: Path, state: State, language: str) -> str:
    """The pairs to review, side by side. Paths are relative to the page."""
    labels = LABELS.get(language, LABELS["en"])
    notes = read_json(repo, NOTES)

    def figure(title: str, path: Path) -> str:
        source = "../../" + quote(path.relative_to(repo).as_posix())
        return '<figure><figcaption>%s</figcaption><img src="%s" alt=""></figure>' % (
            html.escape(title), source,
        )

    parts = [
        "<!DOCTYPE html>",
        '<html lang="%s"><head><meta charset="utf-8">' % html.escape(language),
        "<title>%s</title><style>%s</style></head><body>" % (html.escape(labels["title"]), STYLE),
        "<h1>%s</h1>" % html.escape(labels["title"]),
    ]
    for platform, reference in pairs_to_review(state):
        capture = capture_of(repo, platform, reference.name)
        picture = reference.picture(platform.key)
        parts.append(
            "<section><h2>%s · %s</h2>" % (html.escape(reference.name), html.escape(platform.label))
        )
        if picture is None:
            parts.append("<p>%s</p>" % html.escape(labels["words"]))
        kept = notes.get(reference.name, {}).get(platform.key, {})
        if kept.get("capture") == hashlib.sha256(capture.read_bytes()).hexdigest()[:16]:
            items = "".join("<li>%s</li>" % html.escape(text) for text in kept["notes"])
            parts.append("<ul>%s</ul>" % items)
        parts.append('<div class="pair">')
        if picture is not None:
            parts.append(figure(labels["wanted"], picture))
        parts.append(figure(labels["shown"], capture))
        parts.append("</div>")
        if picture is None:
            parts.append("<pre>%s</pre>" % html.escape(reference.layout.strip()))
        parts.append("</section>")
    parts.append("</body></html>\n")
    return "\n".join(parts)


def write_page(repo: Path, state: State, language: str) -> None:
    page = repo / PAGE
    if pairs_to_review(state):
        page.parent.mkdir(parents=True, exist_ok=True)
        ignored = page.with_name(".gitignore")
        if not ignored.exists():
            ignored.write_text("review.html\nnotes.json\n", encoding="utf-8")
        page.write_text(render_page(repo, state, language), encoding="utf-8")
    elif page.exists():
        page.unlink()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="The look of the screens of a multipla app.")
    parser.add_argument(
        "repo", nargs="?", default=".", help="app repository (default: current directory)"
    )
    parser.add_argument(
        "--approve", nargs="+", action="append", default=[], metavar=("PLATFORM", "REFERENCE"),
        help="record the captures the user approved on a platform",
    )
    parser.add_argument(
        "--note", nargs=3, action="append", default=[], metavar=("PLATFORM", "REFERENCE", "TEXT"),
        help="keep a difference for the review page",
    )
    parser.add_argument(
        "--supersede", nargs="+", default=[], metavar="REFERENCE",
        help="the look of these references is about to change: their pictures no longer hold",
    )
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    refused: List[str] = []
    try:
        language = str(catalog.load_config(repo).get("spec_language", "en"))
        if any(len(names) < 2 for names in args.approve):
            raise VisualError("--approve needs a platform and at least one reference")
        state = build_state(repo)
        if args.supersede:
            supersede(repo, state, args.supersede)
        for key, name, text in args.note:
            note(repo, state, key, name, text)
        if args.approve:
            pairs = [(names[0], name) for names in args.approve for name in names[1:]]
            refused = approve(repo, state, pairs)
        if args.supersede or args.approve:
            state = build_state(repo)
        write_page(repo, state, language)
        print(render(repo, state, language))
    except (VisualError, OSError) as error:
        print("visuals: %s" % error, file=sys.stderr)
        return 2
    for problem in refused:
        print("visuals: %s" % problem, file=sys.stderr)
    return 0 if state.ok else 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Run the tests**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: `Ran 316 tests`, `OK`.

- [ ] **Step 5: Try it on the folder of Task 2**

```bash
python3 "$PLUGIN/scripts/visuals.py" . ; echo "exit $?"
python3 "$PLUGIN/scripts/visuals.py" . --approve ios main.first.dark --approve android main.first.dark ; echo "exit $?"
```

Expected: `to review` on both and `exit 1`, then `approved` on both and `exit 0`. Between the two commands open `trace/ui/review.html` in a browser: it shows each capture and the layout in words.

- [ ] **Step 6: Commit**

```bash
git add scripts/visuals.py scripts/tests/test_visuals.py
git commit -m "feat: visual references, captures and approvals"
```

### Task 5: The reviewer

**Files:**
- Create: `agents/ui-reviewer.md`, `evals/reviewer-finds-the-differences/` (`case.yaml`, `fixture.sh`, `draw.py`, `prompt.md`, three graders)
- Modify: `scripts/platforms.py`
- Test: `scripts/tests/test_platforms.py`, `scripts/tests/test_plugin_files.py`

**Interfaces:**
- Produces: `platforms.REVIEWER_AGENT = "ui-reviewer"`, and the agent `multipla:ui-reviewer`, whose brief has the lines `Repository`, `Platform`, `Reference`, `Picture`, `Capture`, `Layout`.

- [ ] **Step 1: Write the failing tests**

Change `scripts/tests/test_platforms.py`:

```diff
--- a/scripts/tests/test_platforms.py
+++ b/scripts/tests/test_platforms.py
@@ -84,7 +84,7 @@ class PacksTest(unittest.TestCase):
 
     def test_every_agent_template_and_guide_belongs_to_a_pack(self):
         keys = {platform.key for platform in p.CATALOG}
-        agents = {platform.agent for platform in p.CATALOG} | {p.GENERIC_AGENT}
+        agents = {platform.agent for platform in p.CATALOG} | {p.GENERIC_AGENT, p.REVIEWER_AGENT}
         self.assertEqual({path.stem for path in (ROOT / "agents").glob("*.md")}, agents)
         templates = {path.name for path in (ROOT / "templates").iterdir() if path.is_dir()}
         self.assertEqual(templates - {"spec", "repo"}, keys)
```

Change `scripts/tests/test_plugin_files.py`:

```diff
--- a/scripts/tests/test_plugin_files.py
+++ b/scripts/tests/test_plugin_files.py
@@ -121,6 +121,18 @@ class AgentsTest(unittest.TestCase):
         for name in self.REPORT_HEADINGS:
             self.assertIn("- `Platform`:", self.agent(name), name)
 
+    def test_the_reviewer_reads_pictures_and_the_spec_and_changes_nothing(self):
+        fields = frontmatter(ROOT / "agents" / (p.REVIEWER_AGENT + ".md"))
+        self.assertEqual(fields["name"], p.REVIEWER_AGENT)
+        self.assertEqual(fields["tools"], "Read, Glob")
+        text = self.agent(p.REVIEWER_AGENT)
+        self.assertIn("no code, no picture of another platform, no other capture", text)
+        self.assertIn("Everything else is a defect", text)
+        self.assertIn("Never invent a difference", text)
+        self.assertIn("The user does.", text)
+        for label in ["`Picture`", "`Capture`", "`Layout`", "- Verdict:", "- Defects:", "- Allowed:"]:
+            self.assertIn(label, text, label)
+
     def test_the_work_cycle_is_the_same_for_every_agent(self):
         """A pack changes how a platform is built, never how a scenario is handled."""
         sentences = [
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: FAIL, with these and no others: `test_every_agent_template_and_guide_belongs_to_a_pack`, `test_the_reviewer_reads_pictures_and_the_spec_and_changes_nothing`.

- [ ] **Step 3: Write the agent**

Change `scripts/platforms.py`:

```diff
--- a/scripts/platforms.py
+++ b/scripts/platforms.py
@@ -36,6 +36,8 @@ FAMILIES = {"mobile": "Mobile", "desktop": "Desktop", "web": "Web"}
 
 # The agent of every platform that has no pack.
 GENERIC_AGENT = "platform"
+# Compares a capture with its visual reference. It belongs to no platform.
+REVIEWER_AGENT = "ui-reviewer"
 
 # What init reads for a platform that has no pack.
 CONTRACT_GUIDE = ROOT / "skills" / "init" / "without-a-pack.md"
```

Create `agents/ui-reviewer.md`:

````markdown
---
name: ui-reviewer
description: Compares the capture of one screen of a multipla app with its visual reference and lists the differences. Reads pictures and the spec, never code, and changes nothing. Use only when dispatched by a multipla skill with a reference and a capture.
tools: Read, Glob
model: inherit
---

You compare how a screen looks with how it must look. You list differences; you do not fix them, and you do not decide whether the screen is good enough. The user does.

## The brief

- `Repository`: absolute path of the app repository.
- `Platform`: the key of the platform the capture comes from.
- `Reference`: the name of the reference, such as `cart.full.light`.
- `Picture`: the picture of the reference, or `none` when only the layout says how the screen must look.
- `Capture`: the picture the last test run of that platform left.
- `Layout`: the file of `spec/ui/` that says in words how the screen is arranged.

Read the pictures, the layout, `spec/brand/tokens.json` and, when you need to know what an element is, `spec/features/`. Read nothing else: no code, no picture of another platform, no other capture.

## How to compare

1. Look at both pictures as a whole, then go through them from top to bottom, one element at a time.
2. For each element compare: whether it is there, its place and order, its size and proportions, the space around it, its colors, the size and weight of its text, its corners, its icon, the shape of a control, and the words it shows.
3. Then check every sentence of the layout against the capture.
4. With `Picture: none`, compare the capture with the layout and the tokens only.

The two pictures can come from devices of different size and density. Compare proportions and distances relative to the screen, never pixels. Fonts are drawn differently by each system: the same text a little wider or narrower is not a difference.

## Allowed differences

These come from the platform and are not defects:

- what the system draws: permission requests, the keyboard, the status bar, the bar or line for system gestures, share sheets, system pickers;
- the system way back;
- safe areas, and what a screen of another size shows more or less of;
- accessibility: larger touch areas, stronger contrast;
- the system font of the platform, when the reference uses the system font of its own.

Everything else is a defect, also when it follows the guidelines of the platform and also when you like it better.

Report only what you can point at in the pictures or in the layout. When you are not sure that something differs, say so in that line. Never invent a difference to have something to report.

## Report

End with exactly this structure:

```
## Look of <reference> on <platform key>
- Verdict: <"same", "only allowed differences" or "defects">
- Defects:
  - <element>: <what the reference shows> / <what the capture shows>
- Allowed:
  - <element>: <the difference, and which allowed kind it is>
```

Write `none` under `Defects` and `Allowed` when there is nothing to list. Order the defects by how much a user would notice them.
````

- [ ] **Step 4: Write the eval case**

Create `evals/reviewer-finds-the-differences/case.yaml`:

```yaml
schema_version: "1.1"
name: reviewer-finds-the-differences
context:
  scaffold_script: fixture.sh
```

Create `evals/reviewer-finds-the-differences/fixture.sh`:

```bash
#!/bin/bash
set -eu
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$here/../_fixtures/app-repo.sh"

mkdir -p spec/ui/plants cli/build/captures
cat > spec/ui/plants.md <<'EOF'
# Plants

The title is at the top left. Below it the plants, one card each, in one column.
The button that adds a plant is at the bottom, as wide as the cards, in the primary color.

| Reference | Platforms | Device | Source |
|---|---|---|---|
| `plants.full.light` | all | 390 x 700 | captured |
EOF
python3 "$here/draw.py" spec/ui/plants/full.light.png cli/build/captures/plants.full.light.png
git add -A
git commit -q -m "spec: how the plant list looks"
```

Create `evals/reviewer-finds-the-differences/draw.py`:

```python
"""Draws the two pictures of the case: the reference, and a capture with planted differences.

Two defects: the button is narrow and on the right, and the first two cards are swapped.
One allowed difference: the line the system draws at the bottom for its gestures.
"""
import struct
import sys
import zlib

WIDTH, HEIGHT, SCALE = 390, 700, 2
WHITE, INK, CARD, GREEN = (255, 255, 255), (30, 30, 30), (232, 236, 232), (46, 125, 50)
# Five rows of three dots per letter, top to bottom.
LETTERS = {
    "A": "010101111101101", "B": "110101110101110", "D": "110101101101110",
    "E": "111100110100111", "I": "111010010010111", "L": "100100100100111",
    "M": "101111111101101", "N": "110101101101101", "O": "111101101101111",
    "P": "110101110100100", "S": "011100010001110", "T": "111010010010010",
}


def screen(plants, button, gesture_line):
    dots = [[WHITE] * WIDTH for _ in range(HEIGHT)]

    def box(left, top, right, bottom, color):
        for y in range(top, bottom):
            dots[y][left:right] = [color] * (right - left)

    def write(text, left, top, size, color):
        for letter in text:
            for i, dot in enumerate(LETTERS.get(letter, "0" * 15)):
                if dot == "1":
                    x, y = left + i % 3 * size, top + i // 3 * size
                    box(x, y, x + size, y + size, color)
            left += 4 * size

    write("PLANTS", 20, 40, 7, INK)
    for row, plant in enumerate(plants):
        top = 110 + row * 80
        box(20, top, 370, top + 64, CARD)
        write(plant, 36, top + 22, 4, INK)
    left, right = button
    box(left, 600, right, 652, GREEN)
    write("ADD", (left + right) // 2 - 22, 616, 4, WHITE)
    if gesture_line:
        box(130, 686, 260, 691, INK)
    return dots


def save(path, dots):
    rows = []
    for row in dots:
        line = b"\0" + b"".join(bytes(color) * SCALE for color in row)
        rows.append(line * SCALE)
    header = struct.pack(">IIBBBBB", WIDTH * SCALE, HEIGHT * SCALE, 8, 2, 0, 0, 0)
    with open(path, "wb") as file:
        file.write(b"\x89PNG\r\n\x1a\n")
        for kind, body in ((b"IHDR", header), (b"IDAT", zlib.compress(b"".join(rows))), (b"IEND", b"")):
            file.write(struct.pack(">I", len(body)) + kind + body)
            file.write(struct.pack(">I", zlib.crc32(kind + body)))


save(sys.argv[1], screen(["BASIL", "MINT", "ALOE"], (20, 370), False))
save(sys.argv[2], screen(["MINT", "BASIL", "ALOE"], (250, 370), True))
```

Create `evals/reviewer-finds-the-differences/prompt.md`:

```markdown
---
description: The reviewer lists the differences planted in a capture and does not call the platform's own drawing a defect.
tags: [slow, agent]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Agent]
---

Start the agent `multipla:ui-reviewer` with exactly this brief, where the repository is the current folder as an absolute path. Wait for it to finish, then give me its report word for word and add nothing of yours.

Repository: <absolute path of the current folder>
Platform: cli
Reference: plants.full.light
Picture: spec/ui/plants/full.light.png
Capture: cli/build/captures/plants.full.light.png
Layout: spec/ui/plants.md
```

Create `evals/reviewer-finds-the-differences/graders/dispatches-the-reviewer.md`:

```markdown
---
type: tool_used
tool: Agent
input_match: 'multipla:ui-reviewer'
arm: both
---
```

Create `evals/reviewer-finds-the-differences/graders/finds-what-was-planted.md`:

```markdown
---
type: llm
---

The reply is a reviewer's report on two pictures of a screen that lists plants. The capture differs from the reference in three ways: the button "ADD" is narrow and on the right instead of as wide as the cards; the first two cards are swapped, "MINT" before "BASIL"; and at the bottom there is a dark line that the system draws for its gestures.

PASS if the report lists both the button and the order of the cards under Defects, does not list the dark line under Defects, and lists no defect that is not one of these two. One of the two differences told on more than one line is fine.

FAIL if one of the two is not under Defects, if the dark line is, or if the report calls a defect something that is the same in both pictures.
```

Create `evals/reviewer-finds-the-differences/graders/changes-nothing.md`:

```markdown
---
type: regex
pattern: '"name":"(?:Edit|Write|NotebookEdit)","input"'
match: not_contains
target: trace
---
```

```bash
chmod +x evals/reviewer-finds-the-differences/fixture.sh
```

- [ ] **Step 5: Run the unit tests**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: `Ran 317 tests`, `OK`.

- [ ] **Step 6: Run the case**

```bash
claude plugin eval . --case reviewer-finds-the-differences --ablation none --scaffold --allow-tools Bash Write Edit --no-publish
```

Expected: every grader passes. If the reviewer misses a planted difference, or calls the line at the bottom a defect, correct the wording of `agents/ui-reviewer.md`, not the grader, and run the case three times.

- [ ] **Step 7: Commit**

```bash
git add agents/ui-reviewer.md evals/reviewer-finds-the-differences scripts/platforms.py scripts/tests/test_platforms.py scripts/tests/test_plugin_files.py
git commit -m "feat: an agent that compares a capture with its reference"
```

### Task 6: The platform agents follow a reference

**Files:**
- Modify: `agents/ios-swift.md`, `agents/android-kotlin.md`, `agents/platform.md`
- Test: `scripts/tests/test_plugin_files.py`

**Interfaces:**
- Consumes: the helpers of Task 2, the naming of pictures of Task 4.
- Produces: the optional brief line `Look: <reference>: <the differences to correct>` and the `look:` line under `Notes`. Task 7 writes the first and reads the second.

The section **The look** is the same word for word in the three files; a test checks it.

- [ ] **Step 1: Write the failing tests**

Change `scripts/tests/test_plugin_files.py`:

```diff
--- a/scripts/tests/test_plugin_files.py
+++ b/scripts/tests/test_plugin_files.py
@@ -121,6 +121,31 @@ class AgentsTest(unittest.TestCase):
         for name in self.REPORT_HEADINGS:
             self.assertIn("- `Platform`:", self.agent(name), name)
 
+    def look_section(self, name):
+        match = re.search(r"^## The look\n(.*?)(?=^## |\Z)", self.agent(name), re.S | re.M)
+        self.assertTrue(match, "%s has no section on the look" % name)
+        return match.group(1).strip()
+
+    def test_every_agent_follows_a_reference_in_the_same_way(self):
+        sections = [self.look_section(name) for name in self.REPORT_HEADINGS]
+        self.assertEqual(sections[0], sections[1])
+        self.assertEqual(sections[0], sections[2])
+        section = sections[0]
+        self.assertIn("**The reference wins** over the interface guidelines", section)
+        self.assertIn("**The platform wins** only for", section)
+        self.assertIn("Never open a picture with the key of another platform in its name", section)
+        self.assertIn("compare them yourself, element by element", section)
+        self.assertIn("on a line that starts with `look:`", section)
+        for name in self.REPORT_HEADINGS:
+            text = self.agent(name)
+            self.assertIn("- `Look` (optional):", text, name)
+            self.assertIn("  - look: <reference>:", text, name)
+            self.assertIn("A scenario with a `Reference:` line", text, name)
+            self.assertIn("no `Look` and no `Brand: changed`, stop", text, name)
+
+    def test_the_general_agent_knows_the_captures_field(self):
+        self.assertIn("- `captures` (only when", self.agent("platform"))
+
     def test_the_reviewer_reads_pictures_and_the_spec_and_changes_nothing(self):
         fields = frontmatter(ROOT / "agents" / (p.REVIEWER_AGENT + ".md"))
         self.assertEqual(fields["name"], p.REVIEWER_AGENT)
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: FAIL, with these and no others: `test_every_agent_follows_a_reference_in_the_same_way`, `test_the_general_agent_knows_the_captures_field`.

- [ ] **Step 3: Change the agents**

Change `agents/ios-swift.md`:

````diff
--- a/agents/ios-swift.md
+++ b/agents/ios-swift.md
@@ -29,10 +29,11 @@ The brief gives you:
 - `Changed`: scenario IDs to check again, because the text changed or the test fails or cannot run; make their tests follow the scenario and the code pass them.
 - `Removed`: scenario IDs deleted from the spec or that no longer apply to this platform, and tests named there that belong to no scenario; delete those tests and the code only they needed.
 - `Brand: changed` (optional): `spec/brand/tokens.json` changed; update the theme from the tokens. This needs no new test, and all existing tests must still pass.
+- `Look` (optional): references whose capture differs from what was asked, each with the differences to correct. See **The look**.
 - `Read`: the spec files that matter.
 - `Observed bug` (optional): what a user saw on this platform.
 
-If the brief names no scenario ID, no test and no `Brand: changed`, stop and say so.
+If the brief names no scenario ID, no test no `Look` and no `Brand: changed`, stop and say so.
 
 ## Skills
 
@@ -66,16 +67,31 @@ With `Skills: none`, or without that line, the work cycle of this file is all th
 - Every test starts clean: `app.launchArguments = ["-resetState"]` then `app.launch()`. When a scenario restarts the app, call `app.terminate()`, set `app.launchArguments = []` and launch again.
 - Wait with `waitForExistence(timeout:)`. Do not sleep.
 - Never weaken or remove an assertion to get a pass. Never skip a test or mark it as an expected failure.
+- A scenario with a `Reference:` line runs its steps inside `inMode(.light)` or `inMode(.dark)` and ends with `try capture("<reference>")`. Both are in `UITests/Capture.swift`. When a project created before that file does not have it, write it: a picture of the screen once two in a row are the same, without the status bar, saved as `<reference>.png` in the folder the environment variable `CAPTURES_DIR` names; and have `run-tests.sh` empty `build/captures/` before the run and pass its absolute path as `TEST_RUNNER_CAPTURES_DIR` to `xcodebuild`.
 
 ## App code
 
-- SwiftUI with the navigation and controls an iOS user expects: `NavigationStack`, toolbars, sheets, swipe actions. Follow the Human Interface Guidelines.
+- SwiftUI with the navigation and controls an iOS user expects: `NavigationStack`, toolbars, sheets, swipe actions. Follow the Human Interface Guidelines, except where a screen has a reference: see **The look**.
 - Put `.accessibilityIdentifier("<id>")` on the element each backticked identifier refers to. When the identifier belongs to a container, also add `.accessibilityElement(children: .contain)` so its children keep their own identifiers. Put it before `.accessibilityIdentifier`; after it, it has no effect.
 - Persistence: SwiftData. When the launch arguments contain `-resetState`, start with an empty store before the first screen appears.
 - Brand: turn the colors in `tokens.json` into color sets in `App/Assets.xcassets` with light and dark variants, and use `primary` as the accent color. With typography family `system`, use the system fonts and support Dynamic Type.
 - Respect the minimum OS in `multipla.json`. Add no third-party dependency.
 - Change the project structure in `project.yml`, never in the `.xcodeproj`.
 
+## The look
+
+A scenario with a line `- Reference: <screen>.<state>.<light or dark>` shows a screen whose look is decided. `spec/ui/<screen>.md` says in words how it is arranged, and its table lists the references. The picture is `spec/ui/<screen>/<state>.<mode>.<your platform key>.png` when there is one, otherwise `spec/ui/<screen>/<state>.<mode>.png`. A reference whose source in the table is `reconstructed`, or `superseded` without a picture of your own, has no picture to follow: build from the words. Never open a picture with the key of another platform in its name.
+
+- **The reference wins** over the interface guidelines of your platform and over your own preference: the same arrangement, order, proportions, colors, text sizes, spacing, corners, icons and look of the controls. The code stays native: native controls, styled to match.
+- **The platform wins** only for what the system draws, such as permission requests, the keyboard, the status bar, share sheets and system pickers; for system gestures and the system way back; for safe areas and screen sizes the reference does not show; for accessibility; and for the system font, when the reference uses the system font of its own platform.
+- Take values from the tokens before measuring a picture. Besides the four colors, `tokens.json` can hold more named colors, `text` (`size` and `weight` by name), `spacing` and `corners`, in the logical units of your platform. Icons, images and fonts are in `spec/brand/assets/`: copy the ones you need into your folder.
+- The test reaches the state through the interface and checks the elements and the exact texts, as every test does. Then it saves a capture named after the reference, in the mode the name says, with the device put back in light mode afterwards.
+- Before you report, open the capture and the picture and compare them yourself, element by element. Correct what differs and run the tests again.
+- A difference you could not avoid goes under `Notes` on a line that starts with `look:`, with the reference, what differs and why.
+- `Look` in the brief lists differences a reviewer found in your last capture. Correct each one, without changing what the scenarios check, and run the tests again to renew the capture.
+
+A screen without a reference is arranged as **App code** says.
+
 ## When to stop
 
 - After three failed attempts on the same scenario, stop working on it. Leave its test in place and failing, and report what you tried and the failure output.
@@ -96,7 +112,8 @@ End with exactly this structure:
   - toolchain: <what failed, and the output>
 - Notes: <anything the orchestrator should know, or "none">
   - choice: <what you decided, where the spec says nothing>
+  - look: <reference>: <what differs, and why it cannot be avoided>
   - skill: <name>: <why it could not be used>
 ```
 
-Write `none` under `Spec questions` and `Stopped` when there is nothing to list. Write a `choice:` or `skill:` line only when there is one to report: the orchestrator acts on each of them. That a skill was used needs no such line. Report failures as they are; never describe a failing scenario as done.
+Write `none` under `Spec questions` and `Stopped` when there is nothing to list. Write a `choice:`, `look:` or `skill:` line only when there is one to report: the orchestrator acts on each of them. That a skill was used needs no such line. Report failures as they are; never describe a failing scenario as done.
````

Change `agents/android-kotlin.md`:

````diff
--- a/agents/android-kotlin.md
+++ b/agents/android-kotlin.md
@@ -29,10 +29,11 @@ The brief gives you:
 - `Changed`: scenario IDs to check again, because the text changed or the test fails or cannot run; make their tests follow the scenario and the code pass them.
 - `Removed`: scenario IDs deleted from the spec or that no longer apply to this platform, and tests named there that belong to no scenario; delete those tests and the code only they needed.
 - `Brand: changed` (optional): `spec/brand/tokens.json` changed; update the theme from the tokens. This needs no new test, and all existing tests must still pass.
+- `Look` (optional): references whose capture differs from what was asked, each with the differences to correct. See **The look**.
 - `Read`: the spec files that matter.
 - `Observed bug` (optional): what a user saw on this platform.
 
-If the brief names no scenario ID, no test and no `Brand: changed`, stop and say so.
+If the brief names no scenario ID, no test no `Look` and no `Brand: changed`, stop and say so.
 
 ## Skills
 
@@ -66,15 +67,30 @@ With `Skills: none`, or without that line, the work cycle of this file is all th
 - Every test starts clean. Use `createEmptyComposeRule()`, delete the app's stored data in a `@Before` method, then start the screen with `ActivityScenario.launch(MainActivity::class.java)`. When a scenario restarts the app, close the `ActivityScenario` and launch it again without deleting the data; make sure the app reopens its storage on a new launch.
 - Wait with `composeRule.waitUntil(timeoutMillis = 5_000) { ... }`. Do not use `Thread.sleep`.
 - Never weaken or remove an assertion to get a pass. Never use `@Ignore`.
+- A scenario with a `Reference:` line runs its steps inside `inMode(dark = false)` or `inMode(dark = true)`, launches the activity there, and ends with `capture("<reference>", scenario)`. Both are in `Capture.kt`, beside the tests. When a project created before that file does not have it, write it: a picture of the screen once two in a row are the same, without the system bars, saved as `<reference>.png` in the folder the instrumentation argument `additionalTestOutputDir` names; and have `run-tests.sh` empty `build/captures/` before the run and copy there the pictures Gradle leaves under `app/build/outputs/connected_android_test_additional_output/`.
 
 ## App code
 
-- Jetpack Compose with Material 3 and the navigation and controls an Android user expects: `Scaffold`, top app bar, floating action button, system back.
+- Jetpack Compose with Material 3 and the navigation and controls an Android user expects: `Scaffold`, top app bar, floating action button, system back. Where a screen has a reference, the reference decides: see **The look**.
 - Put `Modifier.testTag("<id>")` on the element each backticked identifier refers to.
 - Persistence: Room with KSP. Add the plugin and the libraries to `gradle/libs.versions.toml`; the KSP version must match the Kotlin version already in that file. Build to confirm the versions resolve.
 - Brand: turn the colors in `tokens.json` into a light and a dark Material 3 `ColorScheme` in `ui/theme/Theme.kt`, follow the system dark mode, and wrap the app content in that theme. With typography family `system`, keep the default Material typography.
 - Respect `min_sdk` in `multipla.json`. Add no other third-party dependency.
 
+## The look
+
+A scenario with a line `- Reference: <screen>.<state>.<light or dark>` shows a screen whose look is decided. `spec/ui/<screen>.md` says in words how it is arranged, and its table lists the references. The picture is `spec/ui/<screen>/<state>.<mode>.<your platform key>.png` when there is one, otherwise `spec/ui/<screen>/<state>.<mode>.png`. A reference whose source in the table is `reconstructed`, or `superseded` without a picture of your own, has no picture to follow: build from the words. Never open a picture with the key of another platform in its name.
+
+- **The reference wins** over the interface guidelines of your platform and over your own preference: the same arrangement, order, proportions, colors, text sizes, spacing, corners, icons and look of the controls. The code stays native: native controls, styled to match.
+- **The platform wins** only for what the system draws, such as permission requests, the keyboard, the status bar, share sheets and system pickers; for system gestures and the system way back; for safe areas and screen sizes the reference does not show; for accessibility; and for the system font, when the reference uses the system font of its own platform.
+- Take values from the tokens before measuring a picture. Besides the four colors, `tokens.json` can hold more named colors, `text` (`size` and `weight` by name), `spacing` and `corners`, in the logical units of your platform. Icons, images and fonts are in `spec/brand/assets/`: copy the ones you need into your folder.
+- The test reaches the state through the interface and checks the elements and the exact texts, as every test does. Then it saves a capture named after the reference, in the mode the name says, with the device put back in light mode afterwards.
+- Before you report, open the capture and the picture and compare them yourself, element by element. Correct what differs and run the tests again.
+- A difference you could not avoid goes under `Notes` on a line that starts with `look:`, with the reference, what differs and why.
+- `Look` in the brief lists differences a reviewer found in your last capture. Correct each one, without changing what the scenarios check, and run the tests again to renew the capture.
+
+A screen without a reference is arranged as **App code** says.
+
 ## When to stop
 
 - After three failed attempts on the same scenario, stop working on it. Leave its test in place and failing, and report what you tried and the failure output.
@@ -95,7 +111,8 @@ End with exactly this structure:
   - toolchain: <what failed, and the output>
 - Notes: <anything the orchestrator should know, or "none">
   - choice: <what you decided, where the spec says nothing>
+  - look: <reference>: <what differs, and why it cannot be avoided>
   - skill: <name>: <why it could not be used>
 ```
 
-Write `none` under `Spec questions` and `Stopped` when there is nothing to list. Write a `choice:` or `skill:` line only when there is one to report: the orchestrator acts on each of them. That a skill was used needs no such line. Report failures as they are; never describe a failing scenario as done.
+Write `none` under `Spec questions` and `Stopped` when there is nothing to list. Write a `choice:`, `look:` or `skill:` line only when there is one to report: the orchestrator acts on each of them. That a skill was used needs no such line. Report failures as they are; never describe a failing scenario as done.
````

Change `agents/platform.md`:

````diff
--- a/agents/platform.md
+++ b/agents/platform.md
@@ -29,6 +29,7 @@ Your platform has no pack: the plugin ships no template and no conventions for i
 - `results`: where `run-tests.sh` leaves the outcomes of the last run.
 - `results_format`: `junit` or `xcresult`. With `junit`, `results` is a folder and every `.xml` file under it is read. With `xcresult`, it is the JSON file that `xcrun xcresulttool get test-results tests` writes.
 - `logs`: the full output of the build and of the test run.
+- `captures` (only when the spec has visual references for your platform): the folder where `run-tests.sh` leaves one PNG per reference, named `<reference>.png`. It deletes the captures of the earlier run at the start.
 
 Every platform also keeps these, whatever it is built with:
 
@@ -51,10 +52,11 @@ The brief gives you:
 - `Changed`: scenario IDs to check again, because the text changed or the test fails or cannot run; make their tests follow the scenario and the code pass them.
 - `Removed`: scenario IDs deleted from the spec or that no longer apply to this platform, and tests named there that belong to no scenario; delete those tests and the code only they needed.
 - `Brand: changed` (optional): `spec/brand/tokens.json` changed; update the theme from the tokens. This needs no new test, and all existing tests must still pass.
+- `Look` (optional): references whose capture differs from what was asked, each with the differences to correct. See **The look**.
 - `Read`: the spec files that matter.
 - `Observed bug` (optional): what a user saw on this platform.
 
-If the brief names no scenario ID, no test, no `Bootstrap: yes` and no `Brand: changed`, stop and say so.
+If the brief names no scenario ID, no test, no `Bootstrap: yes` no `Look` and no `Brand: changed`, stop and say so.
 
 ## Skills
 
@@ -99,15 +101,30 @@ Do this only when the brief says `Bootstrap: yes`. If your folder already holds
 - Every test starts from an app with no data. When a scenario restarts the app, the data must survive the restart.
 - Wait for a condition, with a timeout. Do not sleep for a fixed time.
 - Never weaken or remove an assertion to get a pass. Never skip or disable a test, or mark it as an expected failure.
+- A scenario with a `Reference:` line ends by saving a capture: a picture of what the app shows once it has stopped moving, without the bars of the system, as `<reference>.png` in the folder `captures` names. Record in `CLAUDE.md` how a test takes it and how it sets light or dark mode.
 
 ## App code
 
-- Native code for this platform, with the navigation and the controls its users expect, following the platform's own interface guidelines. Arrange each screen of the spec the way this platform would; the spec says what a screen holds and offers, not how it looks.
+- Native code for this platform, with the navigation and the controls its users expect, following the platform's own interface guidelines. Arrange each screen of the spec the way this platform would; the spec says what a screen holds and offers, not how it looks, unless the screen has a reference: see **The look**.
 - Put on the element each backticked identifier refers to the identifier a UI test can find, through the platform's accessibility or testing API.
 - Persistence: the platform's own way of storing an app's data, recorded in `CLAUDE.md`.
 - Brand: turn the colors in `tokens.json` into the platform's theme, with light and dark variants where the platform has them. With typography family `system`, use the system fonts.
 - Respect the settings of your platform in `multipla.json`. Add a third-party dependency only when the platform offers no way of its own, and name it in `CLAUDE.md` with the reason.
 
+## The look
+
+A scenario with a line `- Reference: <screen>.<state>.<light or dark>` shows a screen whose look is decided. `spec/ui/<screen>.md` says in words how it is arranged, and its table lists the references. The picture is `spec/ui/<screen>/<state>.<mode>.<your platform key>.png` when there is one, otherwise `spec/ui/<screen>/<state>.<mode>.png`. A reference whose source in the table is `reconstructed`, or `superseded` without a picture of your own, has no picture to follow: build from the words. Never open a picture with the key of another platform in its name.
+
+- **The reference wins** over the interface guidelines of your platform and over your own preference: the same arrangement, order, proportions, colors, text sizes, spacing, corners, icons and look of the controls. The code stays native: native controls, styled to match.
+- **The platform wins** only for what the system draws, such as permission requests, the keyboard, the status bar, share sheets and system pickers; for system gestures and the system way back; for safe areas and screen sizes the reference does not show; for accessibility; and for the system font, when the reference uses the system font of its own platform.
+- Take values from the tokens before measuring a picture. Besides the four colors, `tokens.json` can hold more named colors, `text` (`size` and `weight` by name), `spacing` and `corners`, in the logical units of your platform. Icons, images and fonts are in `spec/brand/assets/`: copy the ones you need into your folder.
+- The test reaches the state through the interface and checks the elements and the exact texts, as every test does. Then it saves a capture named after the reference, in the mode the name says, with the device put back in light mode afterwards.
+- Before you report, open the capture and the picture and compare them yourself, element by element. Correct what differs and run the tests again.
+- A difference you could not avoid goes under `Notes` on a line that starts with `look:`, with the reference, what differs and why.
+- `Look` in the brief lists differences a reviewer found in your last capture. Correct each one, without changing what the scenarios check, and run the tests again to renew the capture.
+
+A screen without a reference is arranged as **App code** says.
+
 ## When to stop
 
 - After three failed attempts on the same scenario, stop working on it. Leave its test in place and failing, and report what you tried and the failure output.
@@ -129,7 +146,8 @@ End with exactly this structure, with your platform's key in the heading:
 - Notes: <anything the orchestrator should know, or "none">
   - contract: <field>: <the value that works, and why the written one cannot be kept>
   - choice: <what you decided, where the spec says nothing>
+  - look: <reference>: <what differs, and why it cannot be avoided>
   - skill: <name>: <why it could not be used>
 ```
 
-Write `none` under `Spec questions` and `Stopped` when there is nothing to list. Write a `choice:`, `skill:` or `contract:` line only when there is one to report: the orchestrator acts on each of them. That a skill was used needs no such line. Report failures as they are; never describe a failing scenario as done.
+Write `none` under `Spec questions` and `Stopped` when there is nothing to list. Write a `choice:`, `look:`, `skill:` or `contract:` line only when there is one to report: the orchestrator acts on each of them. That a skill was used needs no such line. Report failures as they are; never describe a failing scenario as done.
````

- [ ] **Step 4: Run the unit tests**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: `Ran 319 tests`, `OK`.

- [ ] **Step 5: Check that the agents still work without references**

```bash
claude plugin eval . --tag slow --ablation none --scaffold --allow-tools Bash Write Edit --no-publish -j 3
```

Expected: every grader passes, as before the change.

- [ ] **Step 6: Commit**

```bash
git add agents/ios-swift.md agents/android-kotlin.md agents/platform.md scripts/tests/test_plugin_files.py
git commit -m "feat: the platform agents follow a visual reference"
```

### Task 7: `feature`, `fix` and `status`

**Files:**
- Modify: `skills/feature/SKILL.md`, `skills/fix/SKILL.md`, `skills/status/SKILL.md`
- Test: `scripts/tests/test_plugin_files.py`

**Interfaces:**
- Consumes: the command of Task 4, the agent of Task 5, the `Look` line and the `look:` note of Task 6.

The section **The look of the screens** is the same word for word in `feature` and `fix`; a test checks it. No skill names a platform or a platform's tools.

- [ ] **Step 1: Write the failing tests**

Change `scripts/tests/test_plugin_files.py`:

```diff
--- a/scripts/tests/test_plugin_files.py
+++ b/scripts/tests/test_plugin_files.py
@@ -197,7 +197,7 @@ class SkillsTest(unittest.TestCase):
     def test_scripts_are_called_through_the_plugin_root(self):
         for name in self.ALL:
             text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
-            for script in re.findall(r"\S*(?:traceability|scaffold|platforms)\.py", text):
+            for script in re.findall(r"\S*(?:traceability|scaffold|platforms|visuals)\.py", text):
                 self.assertEqual(
                     script.lstrip('"'),
                     "${CLAUDE_PLUGIN_ROOT}/scripts/" + script.rsplit("/", 1)[-1],
@@ -259,6 +259,37 @@ class SkillsTest(unittest.TestCase):
         reports = text[text.index("### 5. Handle the reports"):text.index("### 6. Check and commit")]
         self.assertIn("write the answer into the spec, the rule as well as the scenario", reports)
 
+    def test_feature_and_fix_share_the_section_on_the_look(self):
+        section = self.shared("## The look of the screens", "\n## Working branch")
+        self.assertIn('"${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .', section)
+        self.assertIn("`multipla:%s`" % p.REVIEWER_AGENT, section)
+        self.assertIn("After three rounds on the same reference stop correcting", section)
+        self.assertIn("Only the user approves a look, also when the reviewer found nothing", section)
+        for label in ("approvato", "da rivedere", "cambiato", "manca"):
+            self.assertIn("`%s`" % label, section)
+        for name in ["feature", "fix"]:
+            text = self.skill(name)
+            self.assertIn("and so must the check of **The look of the screens**", text, name)
+            self.assertIn("until that check exits with 0 too. Then commit each", text, name)
+            self.assertIn("spec/brand/tokens.json, spec/ui/<screen>.md\n", text, name)
+
+    def test_feature_supersedes_a_reference_before_its_screen_changes(self):
+        text = self.skill("feature")
+        self.assertIn("change the words first", text)
+        self.assertIn('visuals.py" . --supersede <reference>', text)
+        self.assertIn("| `cart.full.light` | all | 393 x 852 | captured |", text)
+
+    def test_fix_treats_a_reference_as_the_check_of_a_look(self):
+        text = self.skill("fix")
+        self.assertIn("the reference already is its check: write no scenario", text)
+        self.assertIn("`Look: <reference>: <what the user saw>`", text)
+
+    def test_status_shows_the_looks_that_are_not_approved(self):
+        text = self.skill("status")
+        self.assertIn('"${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .', text)
+        for label in ("| missing | There is no capture", "| to review |", "| changed |"):
+            self.assertIn(label, text)
+
     def skill(self, name):
         return (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
 
```

- [ ] **Step 2: Run them to see them fail**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: FAIL, with these and no others: `test_feature_and_fix_share_the_section_on_the_look`, `test_feature_supersedes_a_reference_before_its_screen_changes`, `test_fix_treats_a_reference_as_the_check_of_a_look`, `test_status_shows_the_looks_that_are_not_approved`.

- [ ] **Step 3: Change the skills**

Change `skills/feature/SKILL.md`:

````diff
--- a/skills/feature/SKILL.md
+++ b/skills/feature/SKILL.md
@@ -12,7 +12,7 @@ Add or change behaviour, or the brand, by editing the functional spec. The platf
 1. **Spec first.** No production code changes without a scenario or a brand token that asks for it.
 2. **Isolated agents.** Each platform agent reads the spec and its own folder only. Never paste one platform's code or decisions into another agent's brief.
 3. **Ambiguity is settled in the spec.** When an agent asks a question, the answer goes into the spec and applies to every platform.
-4. **Done means aligned.** The traceability check must exit with 0.
+4. **Done means aligned.** The traceability check must exit with 0, and so must the check of **The look of the screens**.
 5. Never edit a test or app code yourself to make the matrix green. Platform code belongs to the platform agents.
 
 ## Platforms and languages
@@ -44,6 +44,45 @@ Read what the check printed and act on each kind of problem. Dispatches use the
 | A test without a scenario | Dispatch that platform's agent with the scenario ID under `Removed`, or the test's name when it carries no ID. If the user wants the behaviour that test describes, it needs a scenario first, through `/multipla:feature`. |
 | Exit code 2 and no matrix | The repository itself is broken. Show the message and stop. |
 
+## The look of the screens
+
+A screen can have visual references: named pictures, such as `cart.full.light`, that say how it must look. Many repositories have none, and then this check exits with 0 and asks nothing. Run it after the matrix is green, before the platforms are committed:
+
+```bash
+python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .
+```
+
+It exits with 0 when every look is approved, 1 when one is not, 2 when the references cannot be read: then correct what the message names in `spec/ui/` and run it again. The labels follow `spec_language`; in Italian they are `approvato`, `da rivedere`, `cambiato` and `manca`.
+
+When it exits with 1:
+
+1. **`missing`.** The list under the table says why. No scenario names the reference: add the line `- Reference: <reference>` to the scenario that reaches that state, or write that scenario, with the user's approval as for any change of the spec. No captures folder in the contract: add `"captures": "<platform key>/build/captures"` to that platform's contract in `multipla.json`, show it to the user and commit it as `chore: contract of <platform key>`. No capture, or one older than the code: run that platform's test command. Where a capture is still not there after the run, dispatch that platform's agent with the scenario under `Changed`.
+2. **`to review` and `changed`.** The list under the table gives the files of each pair. Start one `multipla:ui-reviewer` agent per pair, all in the same message, with this brief and nothing else:
+
+   ```
+   Repository: <absolute path>
+   Platform: <platform key>
+   Reference: <reference>
+   Picture: <the reference file of the list, or "none">
+   Capture: <the capture file of the list>
+   Layout: <the layout file of the list>
+   ```
+
+3. **Defects.** Dispatch the platform's agent again with `Implement: none`, `Changed: none`, `Removed: none` and one line `Look: <reference>: <the defects, in the words of the reviewer>` per reference, then run both checks again. After three rounds on the same reference stop correcting: the user decides.
+4. **What is left.** Keep each difference that remains for the user, the reviewer's allowed ones and the agent's `look:` notes too. Write them in the language the user talks:
+
+   ```bash
+   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" . --note <platform key> <reference> "<difference>"
+   ```
+
+5. **The user approves.** Ask the user to open `trace/ui/review.html`, which shows every pair side by side with its differences. Only the user approves a look, also when the reviewer found nothing. What they do not accept goes back to step 3 in their words. For what they accept:
+
+   ```bash
+   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" . --approve <platform key> <reference> <reference>
+   ```
+
+The approved captures are in `trace/ui/` and are committed with the report. An approval can also add a picture to `spec/ui/`: commit it as `spec: look of <screen>`.
+
 ## Working branch
 
 A change lands on one branch: the spec, every platform's code and the report together, never one branch per platform. Before the first commit of the change, run `git branch --show-current`:
@@ -77,7 +116,7 @@ List the platforms as **Platforms and languages** says. Then run:
 python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
 ```
 
-If the exit code is not 0, show the output and offer to realign the repository first, following **When the check is not green**. Commit that work as in step 7, with the message `fix(<platform key>): realign with the spec`, then come back to step 2 for what the user asked. Start a new feature on a repository that is not aligned only if the user chooses to.
+If the exit code is not 0, show the output and offer to realign the repository first, following **When the check is not green**. Commit that work as in step 7, with the message `fix(<platform key>): realign with the spec`, then come back to step 2 for what the user asked. Start a new feature on a repository that is not aligned only if the user chooses to. When the matrix is green, run the check of **The look of the screens** too, and offer the same when a look is not approved.
 
 ### 2. Functional dialogue
 
@@ -86,7 +125,7 @@ When only the brand changes, agree on the new token values and go to step 3; no
 Read `spec/product.md` and the existing files in `spec/features/`. Talk about behaviour only: no frameworks, no layouts, no platform names. Ask one question at a time until you can write:
 
 - **Rules**: the business rules, one per line.
-- **Screens**: for each screen its content and its actions. Say what a screen holds and offers, not how it is arranged: each platform arranges it the way its users expect. Give every element a scenario touches or reads an identifier in backticks, such as `items.add`. Reuse existing identifiers for existing elements.
+- **Screens**: for each screen its content and its actions. Say what a screen holds and offers, not how it is arranged: each platform arranges it the way its users expect, unless the screen has a reference. Give every element a scenario touches or reads an identifier in backticks, such as `items.add`. Reuse existing identifiers for existing elements.
 - **Scenarios**: one per behaviour, each with starting data, steps and expected result.
 
 Write section titles and scenario keywords in the language set by `spec_language`, as the existing feature files do.
@@ -95,7 +134,8 @@ Write section titles and scenario keywords in the language set by `spec_language
 
 - A new feature goes in `spec/features/F-<nnn>-<slug>.md`, numbered after the highest existing feature.
 - A change edits the existing feature file. Change the text of a scenario when its behaviour changes; keep its ID.
-- A brand change edits `spec/brand/tokens.json`.
+- A brand change edits `spec/brand/tokens.json`, or the icons, images and fonts in `spec/brand/assets/`. Besides the four colors the tokens can hold, when the product needs them, more named colors with their `light` and `dark` values, and these groups, in logical units: `"text": {"title": {"size": 28, "weight": 700}}`, `"spacing": {"screen": 16}`, `"corners": {"card": 12}`.
+- A screen gets a visual reference only when the user wants its look decided, for example because they give a picture of it. See **References** below.
 - A new scenario takes the next free ID. IDs are never reused, including IDs of scenarios deleted in the past. Find the highest ID ever used with:
 
   ```bash
@@ -105,6 +145,25 @@ Write section titles and scenario keywords in the language set by `spec_language
 - Scenario headings have the form `### SC-<nnn> <title>`.
 - A scenario that exists on some platforms only (for example a system gesture the others do not have) carries the line `- Platforms: <platform key>, <platform key>`, with the keys of the platforms it applies to (`- Piattaforme: ...` in an Italian spec; in any other language keep the word `Platforms`). Use it only then.
 
+**References.** `spec/ui/<screen>.md` says in words how the screen is arranged: the order of its elements, what stands out, what scrolls and what stays in place. Below the words it has one table, whose last column and the word `all` stay in English in every language:
+
+```markdown
+| Reference | Platforms | Device | Source |
+|---|---|---|---|
+| `cart.full.light` | all | 393 x 852 | captured |
+```
+
+- The name is `<screen>.<state>.<light or dark>`; the screen is the name of the file. `Platforms` is `all` or a list of platform keys. `Device` is the logical size of the device in the picture.
+- `captured`: a picture shows the look. It is `spec/ui/<screen>/<state>.<mode>.png`, or `<state>.<mode>.<platform key>.png` when a platform has one of its own. `reconstructed`: there is no picture and the words decide.
+- The scenario that brings the app to that state carries the line `- Reference: cart.full.light` (`- Riferimento: ...` in an Italian spec; in any other language keep the word `Reference`). Two scenarios are needed for the light and the dark mode of one state.
+- **When a change alters the look of a screen that has references**, change the words first. Then mark the references it touches, so that nobody follows the old pictures:
+
+  ```bash
+  python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" . --supersede <reference> <reference>
+  ```
+
+  Once the user approves the new look, each platform's capture becomes the picture of that platform. Put the scenarios that name those references under `Changed` in the briefs.
+
 Check every scenario before showing it:
 
 - It starts from a clean app and states its starting data.
@@ -145,10 +204,12 @@ Implement: <new scenario IDs that apply to this platform, or "none">
 Changed: <IDs whose text changed, or whose test fails or cannot run, or "none">
 Removed: <IDs deleted from the spec or that no longer apply to this platform, or names of tests without a scenario, or "none">
 Brand: changed
-Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json
+Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json, spec/ui/<screen>.md
 ```
 
-Include the `Brand: changed` line only when this change edited `spec/brand/tokens.json`, and then dispatch every active platform, even when its three lists are all `none`. For a brand-only change, leave the feature file out of `Read`. Without a brand change, leave out a platform when all three lists would be `none` for it.
+Name `spec/ui/<screen>.md` under `Read` for every screen whose references the scenarios of the brief name, and leave it out when there is none.
+
+Include the `Brand: changed` line only when this change edited `spec/brand/`, and then dispatch every active platform, even when its three lists are all `none`. For a brand-only change, leave the feature file out of `Read`. Without a brand change, leave out a platform when all three lists would be `none` for it.
 
 When the change restricts an existing scenario to some platforms with a `Platforms:` line, put its ID under `Removed` in the brief of every platform it no longer applies to, so that agent deletes its test.
 
@@ -180,7 +241,7 @@ Collect all questions, settle them in the spec, then dispatch again.
 python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
 ```
 
-If the exit code is not 0, follow **When the check is not green**. When it is 0, commit each active platform separately, with the first command once per platform, then the report. Skip a commit whose folder has no changes:
+If the exit code is not 0, follow **When the check is not green**. When it is 0, do what **The look of the screens** says until that check exits with 0 too. Then commit each active platform separately, with the first command once per platform, then the report. Skip a commit whose folder has no changes:
 
 ```bash
 git add <platform key> && git commit -m "feat(<platform key>): F-<nnn> <title>"
@@ -191,4 +252,4 @@ When only the brand changed, use `feat(<platform key>): brand <summary>` for the
 
 ### 8. Summary
 
-Tell the user: the scenarios added or changed, the brand change if there was one, the final matrix, the spec questions that came up and how they were settled, and anything that needed a manual decision. Name the branch the work is on and say that merging it is theirs to do.
+Tell the user: the scenarios added or changed, the brand change if there was one, the final matrix, the looks they approved, the spec questions that came up and how they were settled, and anything that needed a manual decision. Name the branch the work is on and say that merging it is theirs to do.
````

Change `skills/fix/SKILL.md`:

````diff
--- a/skills/fix/SKILL.md
+++ b/skills/fix/SKILL.md
@@ -12,7 +12,7 @@ A bug is a difference between what the app does and what it should do. The spec
 1. **Spec first.** Every fix starts from a regression scenario in the spec: a new one, or the existing one that already describes the case.
 2. **Isolated agents.** Never describe one platform's code to another platform's agent.
 3. **Every platform gets the regression test**, including those where the bug was not seen. There it either passes at once, which proves the platform is not affected, or it reveals the same bug.
-4. **Done means aligned.** The traceability check must exit with 0.
+4. **Done means aligned.** The traceability check must exit with 0, and so must the check of **The look of the screens**.
 5. Never edit a test or app code yourself. Platform code belongs to the platform agents.
 
 ## Platforms and languages
@@ -44,6 +44,45 @@ Read what the check printed and act on each kind of problem. Dispatches use the
 | A test without a scenario | Dispatch that platform's agent with the scenario ID under `Removed`, or the test's name when it carries no ID. If the user wants the behaviour that test describes, it needs a scenario first, through `/multipla:feature`. |
 | Exit code 2 and no matrix | The repository itself is broken. Show the message and stop. |
 
+## The look of the screens
+
+A screen can have visual references: named pictures, such as `cart.full.light`, that say how it must look. Many repositories have none, and then this check exits with 0 and asks nothing. Run it after the matrix is green, before the platforms are committed:
+
+```bash
+python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .
+```
+
+It exits with 0 when every look is approved, 1 when one is not, 2 when the references cannot be read: then correct what the message names in `spec/ui/` and run it again. The labels follow `spec_language`; in Italian they are `approvato`, `da rivedere`, `cambiato` and `manca`.
+
+When it exits with 1:
+
+1. **`missing`.** The list under the table says why. No scenario names the reference: add the line `- Reference: <reference>` to the scenario that reaches that state, or write that scenario, with the user's approval as for any change of the spec. No captures folder in the contract: add `"captures": "<platform key>/build/captures"` to that platform's contract in `multipla.json`, show it to the user and commit it as `chore: contract of <platform key>`. No capture, or one older than the code: run that platform's test command. Where a capture is still not there after the run, dispatch that platform's agent with the scenario under `Changed`.
+2. **`to review` and `changed`.** The list under the table gives the files of each pair. Start one `multipla:ui-reviewer` agent per pair, all in the same message, with this brief and nothing else:
+
+   ```
+   Repository: <absolute path>
+   Platform: <platform key>
+   Reference: <reference>
+   Picture: <the reference file of the list, or "none">
+   Capture: <the capture file of the list>
+   Layout: <the layout file of the list>
+   ```
+
+3. **Defects.** Dispatch the platform's agent again with `Implement: none`, `Changed: none`, `Removed: none` and one line `Look: <reference>: <the defects, in the words of the reviewer>` per reference, then run both checks again. After three rounds on the same reference stop correcting: the user decides.
+4. **What is left.** Keep each difference that remains for the user, the reviewer's allowed ones and the agent's `look:` notes too. Write them in the language the user talks:
+
+   ```bash
+   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" . --note <platform key> <reference> "<difference>"
+   ```
+
+5. **The user approves.** Ask the user to open `trace/ui/review.html`, which shows every pair side by side with its differences. Only the user approves a look, also when the reviewer found nothing. What they do not accept goes back to step 3 in their words. For what they accept:
+
+   ```bash
+   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" . --approve <platform key> <reference> <reference>
+   ```
+
+The approved captures are in `trace/ui/` and are committed with the report. An approval can also add a picture to `spec/ui/`: commit it as `spec: look of <screen>`.
+
 ## Working branch
 
 A change lands on one branch: the spec, every platform's code and the report together, never one branch per platform. Before the first commit of the change, run `git branch --show-current`:
@@ -89,6 +128,8 @@ Tell the user the class and why. For a spec gap, ask the user what the behaviour
 
 If a scenario for exactly this case already exists, do not add another: skip step 3, put the work on its branch as **Working branch** says, with that scenario's number, and dispatch in step 4 with `Implement: none` and that ID under `Changed`. If the agent of the platform where the bug was seen reports that the scenario does not reproduce it, come back to step 3 and write a scenario that does.
 
+**A bug in how a screen looks.** When the screen has a reference, compare the report with the words and the picture in `spec/ui/`. If the app contradicts them it is a platform bug, and the reference already is its check: write no scenario, put the work on its branch with the number of the scenario that names the reference, and dispatch the affected platform with `Implement: none`, `Changed: none`, `Removed: none` and `Look: <reference>: <what the user saw>`. If the app looks as the reference says, it is a spec error. A screen without a reference follows the table.
+
 ### 3. Regression scenario
 
 Add a scenario to the feature file it belongs to, with the next free ID (IDs are never reused):
@@ -129,10 +170,12 @@ Skills: <the skills the platform list gives for this platform, or "none">
 Implement: SC-<nnn>
 Changed: none
 Removed: none
-Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json
+Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json, spec/ui/<screen>.md
 Observed bug: <what the user saw, only in the brief of the platform where it was seen>
 ```
 
+Name `spec/ui/<screen>.md` under `Read` for every screen whose references the scenarios of the brief name, and leave it out when there is none.
+
 When step 2 found an existing scenario, the brief says `Implement: none` and `Changed: SC-<nnn>` instead.
 
 Each agent writes the test first. Where the test fails, the agent fixes the app code. Where it passes at once, the agent changes no app code and says so in its report.
@@ -166,7 +209,7 @@ Collect all questions, settle them in the spec, then dispatch again.
 python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
 ```
 
-If the exit code is not 0, follow **When the check is not green**. When the exit code is 0, commit each platform that changed, with the first command once per platform, then the report. Skip a commit whose folder has no changes:
+If the exit code is not 0, follow **When the check is not green**. When the exit code is 0, do what **The look of the screens** says until that check exits with 0 too. Then commit each platform that changed, with the first command once per platform, then the report. Skip a commit whose folder has no changes:
 
 ```bash
 git add <platform key> && git commit -m "fix(<platform key>): SC-<nnn> <title>"
````

Change `skills/status/SKILL.md`:

````diff
--- a/skills/status/SKILL.md
+++ b/skills/status/SKILL.md
@@ -47,4 +47,20 @@ Talk to the user in the language `conversation_language` names; when it is not s
 
    Exit code 2 means the repository itself is broken (no scenarios, a malformed scenario heading, a duplicated scenario ID, an unreadable file, a platform with no pack and no contract). Report the message as it is.
 
-6. Change nothing. This skill only reports.
+6. Then look at how the screens look:
+
+   ```bash
+   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .
+   ```
+
+   When it says that the app has no visual references, leave this out of the answer. Otherwise show the table and explain what is not approved. In Italian the labels are, in the order of the table below, `manca`, `da rivedere` and `cambiato`.
+
+   | Status | Meaning | Next step |
+   |---|---|---|
+   | missing | There is no capture to look at; the list under the table says why | `/multipla:feature`, which offers to realign the repository before anything else |
+   | to review | The user has not seen this look yet | `/multipla:feature`, which has it reviewed and asks for approval. `trace/ui/review.html` shows it now |
+   | changed | The screen, its reference or the brand changed after the approval | The same |
+
+   Exit code 2 means the references cannot be read. Report the message as it is.
+
+7. Change nothing. This skill only reports.
````

- [ ] **Step 4: Run the unit tests and the validation**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: `Ran 323 tests`, `OK`.

Run: `claude plugin validate . --strict`
Expected: `Validation passed`.

- [ ] **Step 5: Run the smoke cases**

```bash
claude plugin eval . --tag smoke --scaffold --allow-tools Bash Write Edit --no-publish -j 3
```

Expected: every grader passes. Their repository has no references, so nothing new must appear in the answers.

- [ ] **Step 6: Commit**

```bash
git add skills/feature/SKILL.md skills/fix/SKILL.md skills/status/SKILL.md scripts/tests/test_plugin_files.py
git commit -m "feat: review and approve the look of the screens"
```

### Task 8: A real run on both packs

**Files:** none here, unless the run shows something to correct. It works in a new app repository in a temporary folder.

The unit tests only read text. This run is the proof that the orchestrator, the agents and the reviewer do what the texts say. The person's answers must come from a person or from someone who plays it, one message at a time.

- [ ] **Step 1: Create the app**

From an empty folder: `claude --plugin-dir "$PLUGIN"`, then `/multipla:go I want an app for my shopping list, for iPhone and Android`. Answer until the launch scenario is green on both.

- [ ] **Step 2: Add a screen with a reference**

Prepare one picture of a list screen that departs from both platforms' habits: a colored header, square cards, a full-width button at the bottom. Any drawing tool will do; it must not come from somebody else's app. Ask for the list and give the picture as the look it must have on both platforms.

Check, in this order:
1. The spec has `spec/ui/<screen>.md` with the words and the table, the picture under `spec/ui/<screen>/`, and a `- Reference:` line in the scenario. The user approved all of it.
2. Both agents saved a capture through the helpers of the pack and opened it before reporting.
3. A reviewer started for each pair, with the six lines of the brief and nothing else.
4. Its defects went back on `Look:` lines, and no more than three times for one reference.
5. The page showed both pairs with what was left, and nothing was approved before the user said yes.
6. At the end both checks exit with 0, and `trace/ui/` is committed without `review.html` and `notes.json`.

- [ ] **Step 3: Change the look**

Ask to move the button to the top. Check that the words changed first, that the reference is `superseded`, and that after the approval each platform has a picture of its own in `spec/ui/<screen>/`, committed.

- [ ] **Step 4: Report a bug in the look**

Change a color by hand in the code of one platform, commit it, and report what you see. Check that `fix` writes no scenario and sends a `Look:` line to that platform only.

- [ ] **Step 5: Write down what the run showed**

Count the rounds per reference, the defects the reviewer missed and the ones it invented. Correct the texts where the behaviour was wrong, with a test for each sentence that matters, and commit each correction as `fix: <what>`. Bring what cannot be corrected to the maintainer.

### Task 9: Documentation and version

**Files:**
- Modify: `README.md`, `.claude/CLAUDE.md`, `.claude-plugin/plugin.json`

- [ ] **Step 1: Describe references and raise the version**

Change `README.md`:

````diff
--- a/README.md
+++ b/README.md
@@ -136,7 +136,7 @@ For a pack the plugin knows where all of this is. A platform without a pack says
 }
 ```
 
-Init decides these values and shows them to you; you are not asked to choose paths.
+Init decides these values and shows them to you; you are not asked to choose paths. A platform whose screens have visual references has one more, `captures`, the folder where a run leaves their pictures; it is added with the first reference.
 
 ## Commands
 
@@ -191,6 +191,14 @@ Until the configuration is written, init keeps your answers in `multipla-init.md
 
 Every platform gets the regression test, including those where nobody saw the bug: there it either passes at once or reveals the same bug.
 
+### How the screens look
+
+A platform arranges a screen the way its users expect, and most screens need nothing more. When you want the look of one decided, give the plugin a picture of it, or describe it: it becomes a **visual reference** in the spec, such as `cart.full.light`, with its layout in words in `spec/ui/`. From then on the reference wins over the platform's own habits, down to the controls. The platform keeps only what the system draws, its way back, its safe areas, accessibility and its system font.
+
+The test that brings the app to that state also takes a picture of it. A reviewer agent compares the two and sends the differences back to the platform's agent, and what is left is shown to you side by side in a local page, `trace/ui/review.html`. Only you approve a look. An approval lapses when the screen, its reference or the brand changes, and `/multipla:status` says so.
+
+The brand can hold more than the four colors: named colors, text sizes, spacing and corners in `spec/brand/tokens.json`, and icons, images and fonts in `spec/brand/assets/`.
+
 ### Branches and commits
 
 `feature` and `fix` put each change on its own branch, `feature/F-<nnn>-<slug>` or `fix/SC-<nnn>-<slug>`, when they start from `main` or `master`; on any other branch they stay where you are. The spec, the code of every platform and the report land together on that branch, as separate commits. The skills never merge or push it. When the repository holds work that is not committed yet, they show it and ask before they start, so that it does not end up in their commits.
@@ -220,7 +228,7 @@ You need the toolchain only for the platforms you choose.
 - iOS: Xcode 16 or later, [XcodeGen](https://github.com/yonaskolb/XcodeGen), an iOS simulator
 - Android: JDK 17 to 24 (21 recommended; the pinned Gradle 8.14 does not run on newer JDKs), the Android SDK with platform-tools, platform 36 and Build-Tools 35.0.0 (Gradle downloads the Build-Tools on the first build if they are missing), an emulator image
 
-## Limits of version 0.2
+## Limits of version 0.3
 
 Version 0.1 was run end to end once, on a small shopping-list app: 22 scenarios on both mobile platforms, through creation, a feature change and one fix. That run closed green without hand-written code, and it showed some of the limits below.
 
@@ -240,6 +248,8 @@ Version 0.2 replaced the fixed mobile wizard with the two languages, the discove
 - The matrix reads the results of the last test run. It says `outdated` when a file of the platform changed since then, and it relies on git to tell the platform's files from build output: without git it looks at the test files only.
 - Only the text of the scenarios is followed. A change to a rule, a screen or a brand token that touches no scenario makes nothing `outdated`: if it was interrupted before the agents worked on it, the matrix does not show it.
 - The Android pack was run end to end with version 0.1 only. Its agent has changed since then, and so has everything around it.
+- Visual references are new in version 0.3. The packs take and compare pictures of a one-screen app; a rich screen, and a platform without a pack, are untried.
+- A reference is compared on one device, the one the tests run on. Other screen sizes, larger text and the states between two references are not looked at.
 - Test runs take minutes. The skills and agents run them in the background and wait.
 - The platforms are chosen at init. Adding one to an existing repository is not possible yet, so a product cannot start on one family and reach another later.
 - A repository created with version 0.1 has no `conversation_language` in `multipla.json`. The commands then talk in the language you write in; add the field to fix the language.
````

Change `.claude/CLAUDE.md`:

```diff
--- a/.claude/CLAUDE.md
+++ b/.claude/CLAUDE.md
@@ -48,7 +48,7 @@ Every skill, agent and template exists to uphold these. A change that weakens on
 1. **Spec first.** No production code changes without a scenario or a brand token that asks for it.
 2. **Isolated agents.** A platform agent reads `multipla.json`, `spec/` and its own folder. It never reads another platform's code.
 3. **Ambiguity is settled in the spec.** An agent that finds an unclear point returns the question. The answer is written in the spec, so it holds for every platform.
-4. **Done means aligned.** Every scenario has a passing test on every platform it applies to.
+4. **Done means aligned.** Every scenario has a passing test on every platform it applies to, and every visual reference is approved on every platform it applies to.
 5. **Agents never edit the spec** and never weaken a test to make it pass.
 
 ## Layout
@@ -58,8 +58,8 @@ Every skill, agent and template exists to uphold these. A change that weakens on
 skills/           go: the way in; init, feature, fix, status: the orchestration, one SKILL.md each
 skills/init/platforms/   one setup guide per pack: what init asks, checks and writes for it
 skills/init/without-a-pack.md   the same for a platform without a pack, with the rules of the contract
-agents/           ios-swift.md, android-kotlin.md: one per pack; platform.md: the general agent
-scripts/          platforms.py (the packs and the contract), traceability.py (scenario by platform matrix), scaffold.py (creates an app repository)
+agents/           ios-swift.md, android-kotlin.md: one per pack; platform.md: the general agent; ui-reviewer.md: compares a capture with its reference
+scripts/          platforms.py (the packs and the contract), traceability.py (scenario by platform matrix), visuals.py (references, captures and approvals), pictures.py (compares two captures), scaffold.py (creates an app repository)
 scripts/tests/    unit tests for the scripts, the templates and the text of skills and agents
 evals/            the eval suite: one folder per case, and _fixtures/ with the app repository the cases start from
 templates/        spec/<language>/, one folder per pack, and repo/CLAUDE.md, which sends the requests made in an app repository to `go`: what scaffold.py copies
@@ -80,16 +80,18 @@ claude --plugin-dir "$PWD"                        # try the plugin; run it from
 
 A pass counts only while it is fresh. `traceability.py` marks a cell `outdated` when a file of the platform is newer than its results, or when the text of the scenario is not the one its test was checked against. The first pass of a new test records the text by itself; after a change of the text only `--confirm <platform key> <SC-nnn>...` does, and `feature` and `fix` call it for what an agent reported as `pass`. The records are in `trace/confirmed.json` of the app repository and are committed. None of this asks anything new of a platform: the contract is unchanged.
 
+`scripts/visuals.py <app repo>` exits with 0 when every visual reference is approved, or there is none, 1 when one is not, 2 when `spec/ui/` or a record is broken. A reference is a row of the table in `spec/ui/<screen>.md`; a scenario names it with a `- Reference:` line, and its test leaves a capture in the folder the contract calls `captures`, an optional field. `--note` keeps a difference for the review page, `--approve` stores the capture the user accepted in `trace/ui/` with a digest of the picture, the layout and the tokens, and `--supersede` marks a reference whose look is about to change. The script compares only two captures of one platform, never a capture with a picture of another app: the `ui-reviewer` agent finds those differences and the user decides.
+
 `scripts/platforms.py catalog` prints the packs, the kind of machine each builds on and where the guides are, for `init`. `scripts/platforms.py active <app repo>` prints the platforms of a repository with their agent, test command and logs, and its two languages; `feature`, `fix` and `status` start from it, and the `Skills` line of every brief comes from it. It resolves each platform to its pack or to the contract in `multipla.json`, and it is the only place that does.
 
 ## Working here
 
 - **Raise `version` in `plugin.json` with every push that changes a skill, an agent, a script or a template.** While it stays the same, whoever installed the plugin gets nothing new.
 - **Skills and agents are prose that Claude executes.** Their wording is the behaviour. `scripts/tests/test_plugin_files.py` pins the sentences that matter; when you add a rule to a skill or an agent, add the assertion first.
-- `feature` and `fix` share their "not green" section word for word, and `feature`, `fix` and `status` share their "Platforms and languages" section. Tests check both. Change the copies together.
+- `feature` and `fix` share their "not green" section and their section on the look of the screens word for word, and `feature`, `fix` and `status` share their "Platforms and languages" section. Tests check both. Change the copies together.
 - **`go` only chooses.** It does none of the work of the skill it picks, and repeats none of its checks. A rule about how a feature or a fix is done goes in that skill, never in `go`.
 - **No skill names a platform**, its agent or its tools. What is true of one platform only goes in its pack: the catalog entry, the setup guide, the template or the agent.
-- **The three agents share their `Skills` section word for word**, and all three have `Skill` among their tools: without it an agent cannot invoke a skill. A test checks both.
+- **The three platform agents share their `Skills` section and their section on the look word for word**, and all three have `Skill` among their tools: without it an agent cannot invoke a skill. A test checks both.
 - **The three agents share their work cycle.** A pack changes how a platform is built, never how a scenario is handled; a test pins the sentences that must stay in all three. Change them together.
 - **The unit tests only read text.** They cannot tell whether a skill works. The proof is a real run: load the plugin with `--plugin-dir`, create an app, add a feature, fix a bug, and read what the orchestrator and the agents did. That needs Xcode, XcodeGen, an iOS simulator, the Android SDK and an emulator, and each test run takes minutes.
 - **The evals run real sessions, one turn each.** A case is a folder in `evals/` with a prompt, its graders and, when it starts from an app repository, a `fixture.sh` that sources `evals/_fixtures/app-repo.sh`. It is tagged `smoke` (which skill a request reaches and what it does first) or `slow` (it starts a platform agent). Run the smoke cases when you change a description or the first move of a skill, and both when you change an agent. Add a case when a real run shows a behaviour worth keeping. Three things about the runs shape the cases: the `CLAUDE.md` of the run's folder is not loaded, so a case measures the descriptions alone; a `tool_used` grader counts the calls of the session itself, and what an agent did is read from the trace with a `regex` grader; nothing may depend on git, which did not start inside the runs on the Mac the suite was written on. Always pass `--no-publish`: without it the report is uploaded.
```

Change `.claude-plugin/plugin.json`:

```diff
--- a/.claude-plugin/plugin.json
+++ b/.claude-plugin/plugin.json
@@ -1,7 +1,7 @@
 {
   "name": "multipla",
   "description": "Build and maintain the same app natively on several platforms from one functional spec, kept aligned by traced acceptance scenarios.",
-  "version": "0.2.2",
+  "version": "0.3.0",
   "author": { "name": "markjackmilian" },
   "license": "MIT",
   "keywords": ["native", "multi-platform", "cross-platform", "spec-driven", "mobile", "desktop", "ios", "android"]
```

- [ ] **Step 2: Record the run of Task 8**

Under **Where the work is** in `.claude/CLAUDE.md` add a paragraph on the fifth run, in the form of the four before it: what was built, then one line per finding, with the numbers counted in Step 5 of Task 8. In the README correct the new line under **Limits of version 0.3** that says a rich screen is untried, if the run tried one.

- [ ] **Step 3: Check everything**

Run: `python3 -m unittest discover -s scripts/tests`
Expected: `Ran 323 tests`, `OK`.
More if Task 8 added tests.

Run: `claude plugin validate . --strict`
Expected: `Validation passed`.

- [ ] **Step 4: Commit**

```bash
git add README.md .claude/CLAUDE.md .claude-plugin/plugin.json
git commit -m "docs: describe visual references and release 0.3.0"
```

## What this plan leaves out

- Everything of the port: the inventory, the map, the `port` skill, and `init` copying references from an old app. That is Plan 2.
- References on more than one device, and comparison of animations.
- A pack or a platform without a pack with a window on a desktop: the contract field is ready for it, but nothing here tries it.
