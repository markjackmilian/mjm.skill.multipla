from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scaffold as s  # noqa: E402
import traceability as t  # noqa: E402

LANGUAGES = ["en", "it"]
PLACEHOLDER = re.compile(r"__[A-Z][A-Z_]*[A-Z]__")
KNOWN = {"__APP_NAME__", "__APP_TARGET__", "__PACKAGE_PATH__"} | {
    placeholder for fields in s.PLATFORM_FIELDS.values() for placeholder in fields.values()
}
HEX = re.compile(r"^#[0-9A-Fa-f]{6}$")


class SpecTemplatesTest(unittest.TestCase):
    def test_every_language_has_the_same_files(self):
        for language in LANGUAGES:
            root = s.TEMPLATES / "spec" / language
            self.assertTrue((root / "product.md").is_file(), language)
            self.assertTrue((root / "brand" / "tokens.json").is_file(), language)
            self.assertEqual(len(list((root / "features").glob("F-001-*.md"))), 1, language)

    def test_tokens_are_complete(self):
        for language in LANGUAGES:
            path = s.TEMPLATES / "spec" / language / "brand" / "tokens.json"
            tokens = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual(tokens["name"], "__APP_NAME__")
            self.assertEqual(tokens["typography"]["family"], "system")
            for color in ["primary", "onPrimary", "background", "text"]:
                for mode in ["light", "dark"]:
                    self.assertRegex(tokens["colors"][color][mode], HEX, "%s %s" % (color, mode))

    def test_each_language_defines_only_the_launch_scenario(self):
        for language in LANGUAGES:
            with tempfile.TemporaryDirectory() as tmp:
                shutil.copytree(str(s.TEMPLATES / "spec" / language), str(Path(tmp) / "spec"))
                scenarios = t.parse_scenarios(Path(tmp))
                self.assertEqual([scenario.id for scenario in scenarios], ["SC-001"], language)
                feature = next((Path(tmp) / "spec" / "features").glob("*.md"))
                self.assertIn("`app.root`", feature.read_text(encoding="utf-8"))


class PlatformTemplatesTest(unittest.TestCase):
    def test_conventions_name_no_other_platform(self):
        keys = list(s.PLATFORM_FIELDS)
        for key in keys:
            text = (s.TEMPLATES / key / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertIn("Do not read the folder of any other platform.", text, key)
            for other in keys:
                if other != key:
                    self.assertNotIn("../%s/" % other, text, key)


    def test_a_run_leaves_only_its_own_captures(self):
        for key in s.PLATFORM_FIELDS:
            root = s.TEMPLATES / key
            script = (root / "run-tests.sh").read_text(encoding="utf-8")
            cleaning = next(line for line in script.splitlines() if line.startswith("rm -rf"))
            self.assertIn("build/captures", cleaning, key)
            self.assertIn("mkdir -p build/captures", script, key)
            helpers = [path for path in root.rglob("Capture.*") if path.is_file()]
            self.assertEqual(len(helpers), 1, key)
            conventions = (root / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertIn(helpers[0].name, conventions, key)
            self.assertIn("`build/captures/`", conventions, key)

    def test_each_pack_brings_the_captures_into_the_folder_of_the_contract(self):
        ios = (s.TEMPLATES / "ios" / "run-tests.sh").read_text(encoding="utf-8")
        self.assertIn('TEST_RUNNER_CAPTURES_DIR="$PWD/build/captures" xcodebuild test', ios)
        android = (s.TEMPLATES / "android" / "run-tests.sh").read_text(encoding="utf-8")
        folder = "app/build/outputs/connected_android_test_additional_output"
        self.assertIn("CAPTURED=%s\n" % folder, android)
        copy = """find "$CAPTURED" -name '*.png' -exec cp {} build/captures/"""
        self.assertIn(copy, android)
        self.assertLess(android.index("./gradlew connected"), android.index(copy))

    def test_the_first_android_screen_stays_clear_of_the_system_bars(self):
        activity = s.TEMPLATES / "android/app/src/main/java/__PACKAGE_PATH__/MainActivity.kt"
        self.assertIn("safeDrawingPadding()", activity.read_text(encoding="utf-8"))


class SomeTestsOnlyTest(unittest.TestCase):
    """run-tests.sh with scenario IDs, on tools that only write down how they were called."""

    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.base = Path(temporary.name).resolve()

    def tool(self, path, body=""):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('#!/bin/bash\nprintf \'%%s\\n\' "$@" >> "%s/called"\n%s' % (self.base, body))
        path.chmod(0o755)

    def run_script(self, folder, *ids):
        called = self.base / "called"
        if called.exists():
            called.unlink()
        run = subprocess.run(
            ["/bin/bash", str(folder / "run-tests.sh")] + list(ids), stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT, universal_newlines=True,
            env=dict(os.environ, PATH="%s:/usr/bin:/bin" % (self.base / "bin"), ANDROID_HOME=str(self.base / "sdk")),
        )
        return run, called.read_text().splitlines() if called.exists() else []

    def copy(self, key):
        folder = self.base / key
        shutil.copytree(str(s.TEMPLATES / key), str(folder))
        return folder

    def check(self, folder, chosen):
        """`chosen` gives the arguments that choose tests among those of a call."""
        run, called = self.run_script(folder)
        self.assertEqual((run.returncode, chosen(called)), (0, []), run.stdout)
        run, called = self.run_script(folder, "SC-002", "SC-010")
        self.assertEqual(run.returncode, 0, run.stdout)
        some = chosen(called)
        kept = folder / "build" / "captures" / "kept"
        kept.write_text("")
        for unknown in (["SC-099"], ["SC-002", "SC-099"], ["SC-01"], ["sc002"], ["--help"]):
            run, called = self.run_script(folder, *unknown)
            self.assertEqual((run.returncode, called), (2, []), unknown)
            self.assertIn("no test for %s" % unknown[-1], run.stdout)
            self.assertTrue(kept.exists(), "a refused run deletes nothing")
        return some

    def test_ios(self):
        folder = self.copy("ios")
        for name in ("xcodegen", "xcodebuild", "xcrun"):
            self.tool(self.base / "bin" / name)
        (folder / "UITests" / "ItemsUITests.swift").write_text(
            "import XCTest\n\nprivate struct Row {\n    class func make() {}\n}\n\n"
            "@MainActor final class ItemsUITests: XCTestCase {\n"
            "    override class func setUp() {}\n"
            "    @MainActor func test_SC002_addItem() throws {\n    }\n"
            "    func test_SC003_other() {}\n}\n\n"
            "@available(iOS 17.0, *) extension ItemsUITests {\n    func test_SC010_long() async throws {}\n}\n")
        (folder / "UITests" / "Loose.swift").write_text("func test_SC099_ofNoClass() {}\n")
        some = self.check(folder, lambda called: [word for word in called if word.startswith("-only-testing")])
        self.assertEqual(some, [
            "-only-testing:__APP_TARGET__UITests/ItemsUITests/test_SC002_addItem",
            "-only-testing:__APP_TARGET__UITests/ItemsUITests/test_SC010_long",
        ])

    def test_android(self):
        folder = self.copy("android")
        self.tool(folder / "gradlew")
        self.tool(self.base / "sdk" / "platform-tools" / "adb",
                  'case "$*" in devices) printf "emulator-5554\\tdevice\\n";; *) echo 1;; esac\n')
        tests = folder / "app/src/androidTest/java/__PACKAGE_PATH__"
        (tests / "ItemsTest.kt").write_text(
            "package com.example.app\n\nprivate data class Row(val name: String)\n\n"
            "@RunWith(AndroidJUnit4::class)\nclass ItemsTest {\n"
            "    @Test\n    fun sc002_addItem() {\n    }\n    @Test fun sc003_other() = Unit\n}\n")
        (tests / "LongTest.kt").write_text(
            "package com.example.app.long\n\n@RunWith(AndroidJUnit4::class) class LongTest {\n"
            "    @Test\n    fun sc010_long() {}\n}\n")
        (tests / "Loose.kt").write_text("package com.example.app\n\nfun sc099_ofNoClass() {}\n")
        some = self.check(folder, lambda called: [word for word in called if word.startswith("-P")])
        self.assertEqual(some, [
            "-Pandroid.testInstrumentationRunnerArguments.class="
            "com.example.app.ItemsTest#sc002_addItem,com.example.app.long.LongTest#sc010_long",
        ])

    def test_the_conventions_name_it(self):
        for key in s.PLATFORM_FIELDS:
            text = (s.TEMPLATES / key / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertIn("`./run-tests.sh SC-014 SC-015`", text, key)


class PlaceholdersTest(unittest.TestCase):
    def test_templates_use_only_known_placeholders(self):
        for path in sorted(s.TEMPLATES.rglob("*")):
            if path.is_dir():
                continue
            found = set(PLACEHOLDER.findall(path.relative_to(s.TEMPLATES).as_posix()))
            try:
                found |= set(PLACEHOLDER.findall(path.read_text(encoding="utf-8")))
            except UnicodeDecodeError:
                pass
            self.assertEqual(found - KNOWN, set(), str(path))


if __name__ == "__main__":
    unittest.main()
