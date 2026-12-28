from __future__ import annotations

import json
import re
import shutil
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
