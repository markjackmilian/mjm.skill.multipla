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

import platforms as p  # noqa: E402
import traceability as t  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]

IOS = {"bundle_id": "com.example.spesa", "min_os": "18.0", "simulator": "iPhone 17"}
ANDROID = {"application_id": "com.example.spesa", "min_sdk": 26, "avd": "Pixel_9_API_36"}

# A platform without a pack describes itself.
DESKTOP = {
    "label": "Windows",
    "built_with": "C#, WinUI 3",
    "contract": {
        "tests": "windows/Tests/**/*.cs",
        "test_name": r"public\s+void\s+(\w+)\s*\(",
        "results": "windows/build/results",
        "results_format": "junit",
        "logs": ["windows/build/test.log"],
    },
}

CONFIG = {
    "name": "La Spesa",
    "conversation_language": "it",
    "spec_language": "en",
    "platforms": {"ios": IOS, "android": ANDROID},
}


def custom(**contract):
    settings = json.loads(json.dumps(DESKTOP))
    settings["contract"].update(contract)
    return settings


class PacksTest(unittest.TestCase):
    """A pack is everything the plugin ships for one platform."""

    def test_keys_are_unique_and_families_are_known(self):
        keys = [platform.key for platform in p.CATALOG]
        self.assertEqual(len(keys), len(set(keys)))
        for platform in p.CATALOG:
            self.assertIn(platform.family, p.FAMILIES, platform.key)

    def test_the_packs(self):
        self.assertEqual([platform.key for platform in p.CATALOG], ["ios", "android"])

    def test_no_key_is_a_folder_the_repository_already_uses(self):
        for platform in p.CATALOG:
            self.assertNotIn(platform.key, p.RESERVED_KEYS, platform.key)

    def test_a_pack_is_complete(self):
        for platform in p.CATALOG:
            key = platform.key
            self.assertTrue(platform.pack, key)
            self.assertTrue(platform.built_with, key)
            self.assertTrue(platform.host, key)
            self.assertNotEqual(platform.agent, p.GENERIC_AGENT, key)
            self.assertTrue((ROOT / "agents" / (platform.agent + ".md")).is_file(), key)
            self.assertTrue((ROOT / "templates" / key).is_dir(), key)
            script = ROOT / "templates" / key / "run-tests.sh"
            self.assertTrue(os.access(str(script), os.X_OK), key)
            self.assertTrue((ROOT / "templates" / key / "CLAUDE.md").is_file(), key)
            self.assertTrue(p.setup_guide(platform).is_file(), key)
            self.assertTrue(platform.fields, key)
            self.assertIn(platform.results_format, p.RESULT_FORMATS, key)
            self.assertIsNotNone(platform.test_func, key)
            self.assertTrue(platform.logs, key)
            for path in (platform.test_glob, platform.results, platform.captures) + platform.logs:
                self.assertTrue(path.startswith(key + "/"), "%s: %s" % (key, path))

    def test_every_agent_template_and_guide_belongs_to_a_pack(self):
        keys = {platform.key for platform in p.CATALOG}
        agents = {platform.agent for platform in p.CATALOG}
        agents |= {p.GENERIC_AGENT, p.REVIEWER_AGENT, p.READER_AGENT}
        self.assertEqual({path.stem for path in (ROOT / "agents").glob("*.md")}, agents)
        templates = {path.name for path in (ROOT / "templates").iterdir() if path.is_dir()}
        self.assertEqual(templates - {"spec", "repo"}, keys)
        guides = {path.stem for path in (ROOT / "skills" / "init" / "platforms").glob("*.md")}
        self.assertEqual(guides, keys)

    def test_every_setup_guide_has_the_sections_init_reads(self):
        for platform in p.CATALOG:
            text = p.setup_guide(platform).read_text(encoding="utf-8")
            for heading in ("## Settings", "## Toolchain", "## Configuration"):
                self.assertIn("\n%s\n" % heading, text, "%s %s" % (platform.key, heading))
            for field in platform.fields:
                self.assertIn("`%s`" % field, text, "%s %s" % (platform.key, field))
            self.assertIn('"%s": {' % platform.key, text, platform.key)

    def test_the_guide_for_a_platform_without_a_pack_exists(self):
        text = p.CONTRACT_GUIDE.read_text(encoding="utf-8")
        for heading in ("## Settings", "## Toolchain", "## Contract", "## Configuration"):
            self.assertIn("\n%s\n" % heading, text, heading)
        for field in p.CONTRACT_FIELDS + ("captures",):
            self.assertIn("`%s`" % field, text, field)

    def test_the_result_formats_are_the_ones_the_matrix_reads(self):
        self.assertEqual(set(p.RESULT_FORMATS), set(t.READERS))

    def test_spec_languages_are_the_template_folders(self):
        self.assertEqual(p.spec_languages(), ["en", "it"])


class ActivePlatformsTest(unittest.TestCase):
    def active(self, platforms):
        return p.active_platforms({"platforms": platforms})

    def assert_rejected(self, platforms, *fragments):
        with self.assertRaises(p.RepositoryError) as raised:
            self.active(platforms)
        for fragment in fragments:
            self.assertIn(fragment, str(raised.exception))

    def test_a_platform_with_a_pack_comes_from_the_catalog(self):
        (platform,) = self.active({"ios": IOS})
        self.assertIs(platform, p.BY_KEY["ios"])

    def test_a_platform_with_a_contract_describes_itself(self):
        (platform,) = self.active({"windows": DESKTOP})
        self.assertFalse(platform.pack)
        self.assertEqual(platform.key, "windows")
        self.assertEqual(platform.label, "Windows")
        self.assertEqual(platform.built_with, "C#, WinUI 3")
        self.assertEqual(platform.agent, p.GENERIC_AGENT)
        self.assertEqual(platform.fields, {})
        self.assertEqual(platform.tests, "windows/run-tests.sh")
        self.assertEqual(platform.test_glob, "windows/Tests/**/*.cs")
        self.assertEqual(platform.test_func.findall("public void Sc001_Launch() {"), ["Sc001_Launch"])
        self.assertEqual(platform.results, "windows/build/results")
        self.assertEqual(platform.results_format, "junit")
        self.assertEqual(platform.logs, ("windows/build/test.log",))

    def test_the_captures_folder_is_optional_and_stays_inside_the_platform(self):
        self.assertEqual(self.active({"windows": DESKTOP})[0].captures, "")
        (platform,) = self.active({"windows": custom(captures="windows/build/captures")})
        self.assertEqual(platform.captures, "windows/build/captures")
        for wrong in ("build/captures", "windows/../ios/build", "windows/", "", 3, None):
            self.assert_rejected(
                {"windows": custom(captures=wrong)}, "platforms.windows.contract.captures"
            )

    def test_packs_and_other_platforms_live_together_in_their_order(self):
        platforms = self.active({"windows": DESKTOP, "ios": IOS})
        self.assertEqual([platform.key for platform in platforms], ["windows", "ios"])

    def test_a_contract_on_a_key_that_has_a_pack_wins_over_the_pack(self):
        settings = json.loads(json.dumps(DESKTOP).replace("windows/", "ios/"))
        (platform,) = self.active({"ios": dict(settings, label="iOS", built_with="Swift, UIKit")})
        self.assertFalse(platform.pack)
        self.assertEqual(platform.agent, p.GENERIC_AGENT)
        self.assertEqual(platform.built_with, "Swift, UIKit")

    def test_the_label_defaults_to_the_key(self):
        settings = custom()
        del settings["label"]
        (platform,) = self.active({"windows": settings})
        self.assertEqual(platform.label, "windows")

    def test_a_platform_without_a_pack_needs_a_contract(self):
        self.assert_rejected({"windows": {}}, "windows", "no pack", "contract")

    def test_settings_must_be_an_object(self):
        self.assert_rejected({"ios": None}, "platforms.ios")

    def test_the_key_is_a_folder_name(self):
        for key in ("Windows", "win dows", "../win", "1win", "", "win.ui"):
            with self.subTest(key=key):
                self.assert_rejected({key: DESKTOP}, "lowercase")
        self.assertEqual(p.RESERVED_KEYS, {"spec", "trace", "port"})
        guide = p.CONTRACT_GUIDE.read_text(encoding="utf-8")
        self.assertIn("Not `spec`, `trace` or `port`.", guide)
        for key in sorted(p.RESERVED_KEYS):
            with self.subTest(key=key):
                self.assert_rejected({key: DESKTOP}, key, "reserved")

    def test_built_with_is_required(self):
        for value in (None, "", "  ", 5):
            with self.subTest(value=value):
                self.assert_rejected(
                    {"windows": dict(custom(), built_with=value)}, "platforms.windows.built_with"
                )

    def test_every_field_of_the_contract_is_required(self):
        for field in p.CONTRACT_FIELDS:
            with self.subTest(field=field):
                settings = custom()
                del settings["contract"][field]
                self.assert_rejected({"windows": settings}, "platforms.windows.contract.%s" % field)

    def test_the_contract_must_be_an_object(self):
        self.assert_rejected({"windows": dict(custom(), contract=[])}, "platforms.windows.contract")

    def test_paths_stay_inside_the_platform_folder(self):
        for field in ("tests", "results"):
            for value in ("Tests/*.cs", "/abs/windows/x", "windows/../ios/x", "ios/Tests/*.swift",
                          "windows\\Tests", "windows", "", None, 5):
                with self.subTest(field=field, value=value):
                    self.assert_rejected(
                        {"windows": custom(**{field: value})},
                        "platforms.windows.contract.%s" % field,
                    )

    def test_the_tests_glob_must_be_one_the_matrix_can_expand(self):
        for value in ("windows/Tests/**.cs", "windows/**Tests/*.cs"):
            with self.subTest(value=value):
                self.assert_rejected(
                    {"windows": custom(tests=value)}, "platforms.windows.contract.tests", "**"
                )

    def test_a_pattern_that_does_not_compile_says_why(self):
        self.assert_rejected(
            {"windows": custom(test_name="(?<name>x)")},
            "platforms.windows.contract.test_name", "Python",
        )

    def test_logs_are_a_list_of_paths_inside_the_platform_folder(self):
        for value in ("windows/build/test.log", [], ["ios/build/x.log"], [5], None):
            with self.subTest(value=value):
                self.assert_rejected(
                    {"windows": custom(logs=value)}, "platforms.windows.contract.logs"
                )

    def test_the_test_name_pattern_must_capture_the_name(self):
        for value in (r"public void \w+", "(", "", None, 5):
            with self.subTest(value=value):
                self.assert_rejected(
                    {"windows": custom(test_name=value)}, "platforms.windows.contract.test_name"
                )

    def test_the_result_format_must_be_one_the_matrix_reads(self):
        for value in ("trx", "", None):
            with self.subTest(value=value):
                self.assert_rejected(
                    {"windows": custom(results_format=value)},
                    "platforms.windows.contract.results_format",
                )

    def test_the_pattern_matches_at_line_starts(self):
        (platform,) = self.active({"windows": custom(test_name=r"^def (test_\w+)")})
        self.assertEqual(platform.test_func.findall("x = 1\ndef test_sc001_a():\n"), ["test_sc001_a"])


TDD = {"name": "superpowers:test-driven-development", "when": "writing a test and its code"}
VIEWS = {"name": "swiftui-pro", "when": "writing a view"}


class AgentSkillsTest(unittest.TestCase):
    """The skills the owner of an app wants its platform agents to work with."""

    def skills(self, **config):
        config.setdefault("platforms", {"ios": IOS, "android": ANDROID})
        return p.agent_skills(config)

    def assert_rejected(self, fragment, **config):
        with self.assertRaises(p.RepositoryError) as raised:
            self.skills(**config)
        self.assertIn(fragment, str(raised.exception))

    def test_without_any_every_platform_has_none(self):
        self.assertEqual(self.skills(), {"ios": [], "android": []})

    def test_skills_of_the_app_reach_every_platform(self):
        skills = self.skills(agent_skills=[TDD])
        self.assertEqual(skills["ios"], [(TDD["name"], TDD["when"])])
        self.assertEqual(skills["android"], skills["ios"])

    def test_skills_of_a_platform_reach_only_its_agent(self):
        skills = self.skills(
            agent_skills=[TDD], platforms={"ios": dict(IOS, agent_skills=[VIEWS]), "android": ANDROID}
        )
        self.assertEqual([name for name, _ in skills["ios"]], [TDD["name"], VIEWS["name"]])
        self.assertEqual([name for name, _ in skills["android"]], [TDD["name"]])

    def test_a_platform_may_say_when_in_its_own_way(self):
        own = dict(TDD, when="always")
        skills = self.skills(
            agent_skills=[TDD], platforms={"ios": dict(IOS, agent_skills=[own]), "android": ANDROID}
        )
        self.assertEqual(skills["ios"], [(TDD["name"], "always")])
        self.assertEqual(skills["android"], [(TDD["name"], TDD["when"])])

    def test_a_platform_without_a_pack_has_skills_too(self):
        skills = self.skills(platforms={"windows": dict(DESKTOP, agent_skills=[TDD])})
        self.assertEqual(skills, {"windows": [(TDD["name"], TDD["when"])]})

    def test_the_list_must_be_a_list_of_objects(self):
        for value in ("superpowers:tdd", {}, [TDD["name"]], [None], None):
            with self.subTest(value=value):
                self.assert_rejected("agent_skills", agent_skills=value)

    def test_a_skill_needs_a_name_that_is_one_word(self):
        for value in (None, "", "two words", "a\nb", "a|b", "`a`", 5):
            with self.subTest(value=value):
                self.assert_rejected("agent_skills[0].name", agent_skills=[dict(TDD, name=value)])

    def test_a_skill_needs_one_line_that_says_when(self):
        for value in (None, "", "  ", "a\nb", 5):
            with self.subTest(value=value):
                self.assert_rejected("agent_skills[0].when", agent_skills=[dict(TDD, when=value)])

    def test_an_error_in_a_platform_names_the_platform(self):
        self.assert_rejected(
            "platforms.ios.agent_skills[0].name",
            platforms={"ios": dict(IOS, agent_skills=[{"when": "x"}])},
        )


class CliCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)

    def config(self, **changes):
        config = json.loads(json.dumps(CONFIG))
        config.update(changes)
        (self.repo / "multipla.json").write_text(json.dumps(config), encoding="utf-8")

    def run_cli(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = p.main(list(arguments))
        return code, out.getvalue(), err.getvalue()


class CatalogCommandTest(CliCase):
    def test_lists_every_pack(self):
        code, out, _ = self.run_cli("catalog")
        self.assertEqual(code, 0)
        self.assertIn("| Family | Platform | Key | Built with | Builds on |", out)
        self.assertIn("| Mobile | iOS | `ios` | Swift, SwiftUI | macOS |", out)
        self.assertIn("| Mobile | Android | `android` | Kotlin, Jetpack Compose | macOS |", out)

    def test_gives_the_setup_guide_of_each_pack(self):
        _, out, _ = self.run_cli("catalog")
        for platform in p.CATALOG:
            self.assertIn("- `%s`: %s" % (platform.key, p.setup_guide(platform)), out)

    def test_says_that_a_platform_needs_no_pack_and_where_its_guide_is(self):
        _, out, _ = self.run_cli("catalog")
        self.assertIn("## Without a pack", out)
        self.assertIn(str(p.CONTRACT_GUIDE), out)
        self.assertTrue(p.CONTRACT_GUIDE.is_file())

    def test_names_the_spec_template_languages(self):
        _, out, _ = self.run_cli("catalog")
        self.assertIn("Spec templates: en, it", out)


class ActiveCommandTest(CliCase):
    def test_lists_what_a_skill_needs_for_each_active_platform(self):
        self.config()
        code, out, _ = self.run_cli("active", str(self.repo))
        self.assertEqual(code, 0)
        self.assertIn("| Platform | Key | Pack | Agent | Tests | Logs |", out)
        self.assertIn(
            "| iOS | `ios` | yes | `multipla:ios-swift` | `ios/run-tests.sh` |"
            " `ios/build/xcodebuild.log` |",
            out,
        )
        self.assertIn(
            "| Android | `android` | yes | `multipla:android-kotlin` | `android/run-tests.sh` |"
            " `android/build/gradle-test.log`, `android/build/emulator.log` |",
            out,
        )

    def test_a_platform_without_a_pack_gets_the_general_agent(self):
        self.config(platforms={"ios": IOS, "windows": DESKTOP})
        code, out, _ = self.run_cli("active", str(self.repo))
        self.assertEqual(code, 0)
        self.assertIn(
            "| Windows | `windows` | no | `multipla:platform` | `windows/run-tests.sh` |"
            " `windows/build/test.log` |",
            out,
        )

    def test_lists_only_the_active_platforms(self):
        self.config(platforms={"android": ANDROID})
        _, out, _ = self.run_cli("active", str(self.repo))
        self.assertIn("`android`", out)
        self.assertNotIn("`ios`", out)

    def test_gives_the_skills_of_each_agent(self):
        self.config(
            agent_skills=[TDD], platforms={"ios": dict(IOS, agent_skills=[VIEWS]), "android": ANDROID}
        )
        code, out, _ = self.run_cli("active", str(self.repo))
        self.assertEqual(code, 0)
        self.assertIn("## Agent skills", out)
        self.assertIn(
            "- `ios`: superpowers:test-driven-development (when: writing a test and its code);"
            " swiftui-pro (when: writing a view)",
            out,
        )
        self.assertIn(
            "- `android`: superpowers:test-driven-development (when: writing a test and its code)\n",
            out,
        )

    def test_says_none_when_an_agent_has_no_skills(self):
        self.config()
        _, out, _ = self.run_cli("active", str(self.repo))
        self.assertIn("- `ios`: none\n", out)
        self.assertIn("- `android`: none\n", out)

    def test_broken_skills_exit_two(self):
        self.config(agent_skills=[{"name": "x"}])
        code, _, err = self.run_cli("active", str(self.repo))
        self.assertEqual(code, 2)
        self.assertIn("agent_skills[0].when", err)

    def test_gives_both_languages(self):
        self.config()
        _, out, _ = self.run_cli("active", str(self.repo))
        self.assertIn("Conversation language: it", out)
        self.assertIn("Spec language: en", out)

    def test_a_repository_without_a_conversation_language_says_so(self):
        config = json.loads(json.dumps(CONFIG))
        del config["conversation_language"]
        (self.repo / "multipla.json").write_text(json.dumps(config), encoding="utf-8")
        code, out, _ = self.run_cli("active", str(self.repo))
        self.assertEqual(code, 0)
        self.assertIn("Conversation language: not set", out)

    def test_the_current_directory_is_the_default(self):
        self.config()
        previous = os.getcwd()
        os.chdir(str(self.repo))
        self.addCleanup(os.chdir, previous)
        code, out, _ = self.run_cli("active")
        self.assertEqual(code, 0)
        self.assertIn("`ios`", out)

    def test_missing_config_exits_two(self):
        code, _, err = self.run_cli("active", str(self.repo))
        self.assertEqual(code, 2)
        self.assertIn("multipla.json not found", err)

    def test_a_platform_without_pack_or_contract_exits_two(self):
        self.config(platforms={"ios": IOS, "macos": {}})
        code, _, err = self.run_cli("active", str(self.repo))
        self.assertEqual(code, 2)
        self.assertIn("macos", err)
        self.assertIn("no pack", err)

    def test_config_with_wrong_shape_exits_two(self):
        for config in ([], {"platforms": []}, {"platforms": {}},
                       {"platforms": {"ios": {}}, "conversation_language": "IT"}):
            with self.subTest(config=config):
                (self.repo / "multipla.json").write_text(json.dumps(config), encoding="utf-8")
                code, _, err = self.run_cli("active", str(self.repo))
                self.assertEqual(code, 2)
                self.assertIn("platforms: ", err)


if __name__ == "__main__":
    unittest.main()
