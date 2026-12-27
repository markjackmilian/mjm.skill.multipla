from __future__ import annotations

import contextlib
import io
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import scaffold as s  # noqa: E402


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CONFIG = {
    "name": "La Spesa",
    "conversation_language": "it",
    "spec_language": "it",
    "platforms": {
        "ios": {"bundle_id": "com.example.spesa", "min_os": "18.0", "simulator": "iPhone 17"},
        "android": {"application_id": "com.example.spesa", "min_sdk": 26, "avd": "Pixel_9_API_36"},
    },
}

# A platform without a pack describes itself and has no template.
WINDOWS = {
    "label": "Windows",
    "built_with": "C#, WinUI 3",
    "contract": {
        "tests": "windows/Tests/**/*.cs",
        "test_name": "public\\s+void\\s+(\\w+)\\s*\\(",
        "results": "windows/build/results",
        "results_format": "junit",
        "logs": ["windows/build/test.log"],
    },
}

BINARY = b"\xff\xfe\x00__APP_NAME__"


class ScaffoldCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        self.templates = root / "templates"
        self.repo = root / "app"
        self.repo.mkdir()
        write(self.templates / "spec" / "en" / "product.md", "# __APP_NAME__\n")
        write(self.templates / "spec" / "it" / "product.md", "# __APP_NAME__ (it)\n")
        write(
            self.templates / "ios" / "project.yml",
            "name: __APP_TARGET__\nid: __BUNDLE_ID__\nos: __IOS_MIN_OS__\nsim: __IOS_SIMULATOR__\n",
        )
        write(
            self.templates / "ios" / "App" / "__APP_TARGET__App.swift",
            "struct __APP_TARGET__App {}\n",
        )
        write(self.templates / "ios" / ".gitignore", "build/\n")
        write(self.templates / "ios" / "run-tests.sh", "#!/bin/bash\n")
        os.chmod(str(self.templates / "ios" / "run-tests.sh"), 0o755)
        write(
            self.templates / "android" / "app" / "src" / "main" / "java"
            / "__PACKAGE_PATH__" / "MainActivity.kt",
            "package __APPLICATION_ID__\n// min __ANDROID_MIN_SDK__ avd __ANDROID_AVD__\n",
        )
        jar = self.templates / "android" / "gradle" / "wrapper" / "gradle-wrapper.jar"
        jar.parent.mkdir(parents=True)
        jar.write_bytes(BINARY)

    def config(self, **changes):
        config = json.loads(json.dumps(CONFIG))
        config.update(changes)
        write(self.repo / "multipla.json", json.dumps(config))

    def run_scaffold(self):
        return s.scaffold(self.repo, self.templates)

    def read(self, relative):
        return (self.repo / relative).read_text(encoding="utf-8")


class ScaffoldTest(ScaffoldCase):
    def test_creates_spec_and_one_folder_per_platform(self):
        self.config()
        self.assertEqual(self.run_scaffold(), ["spec", "ios", "android"])
        self.assertEqual(self.read("spec/product.md"), "# La Spesa (it)\n")

    def test_writes_the_guide_of_the_repository(self):
        self.config()
        s.scaffold(self.repo)
        guide = (self.repo / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("invoke the skill `multipla:go` before anything else", guide)

    def test_a_guide_that_was_there_is_kept_and_completed(self):
        self.config()
        (self.repo / "CLAUDE.md").write_text("# Mine\n\nMy own rules.\n", encoding="utf-8")
        s.scaffold(self.repo)
        guide = (self.repo / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertTrue(guide.startswith("# Mine\n\nMy own rules.\n\n"), guide[:40])
        self.assertEqual(guide.count("multipla:go"), 1)

    def test_a_guide_that_cannot_be_read_is_an_error_and_writes_nothing(self):
        self.config()
        (self.repo / "CLAUDE.md").write_bytes(b"perch\xe9\n")
        with self.assertRaises(s.ScaffoldError) as raised:
            s.scaffold(self.repo)
        self.assertIn("CLAUDE.md", str(raised.exception))
        self.assertFalse((self.repo / "spec").exists())

    def test_a_guide_is_not_completed_twice(self):
        self.config()
        own = "# Mine\n\nRequests go through multipla:go here.\n"
        (self.repo / "CLAUDE.md").write_text(own, encoding="utf-8")
        s.scaffold(self.repo)
        self.assertEqual((self.repo / "CLAUDE.md").read_text(encoding="utf-8"), own)

    def test_substitutes_names_in_content_and_paths(self):
        self.config()
        self.run_scaffold()
        self.assertEqual(self.read("ios/App/LaSpesaApp.swift"), "struct LaSpesaApp {}\n")
        self.assertEqual(
            self.read("ios/project.yml"),
            "name: LaSpesa\nid: com.example.spesa\nos: 18.0\nsim: iPhone 17\n",
        )

    def test_android_package_becomes_folders(self):
        self.config()
        self.run_scaffold()
        self.assertEqual(
            self.read("android/app/src/main/java/com/example/spesa/MainActivity.kt"),
            "package com.example.spesa\n// min 26 avd Pixel_9_API_36\n",
        )

    def test_copies_hidden_files(self):
        self.config()
        self.run_scaffold()
        self.assertEqual(self.read("ios/.gitignore"), "build/\n")

    def test_keeps_the_executable_bit(self):
        self.config()
        self.run_scaffold()
        self.assertTrue(os.access(str(self.repo / "ios" / "run-tests.sh"), os.X_OK))

    def test_binary_files_are_copied_untouched(self):
        self.config()
        self.run_scaffold()
        jar = self.repo / "android" / "gradle" / "wrapper" / "gradle-wrapper.jar"
        self.assertEqual(jar.read_bytes(), BINARY)

    def test_unknown_language_falls_back_to_english(self):
        self.config(spec_language="fr")
        self.run_scaffold()
        self.assertEqual(self.read("spec/product.md"), "# La Spesa\n")

    def test_only_active_platforms_are_created(self):
        self.config(platforms={"ios": CONFIG["platforms"]["ios"]})
        self.assertEqual(self.run_scaffold(), ["spec", "ios"])
        self.assertFalse((self.repo / "android").exists())

    def test_refuses_to_overwrite_and_writes_nothing(self):
        self.config()
        (self.repo / "android").mkdir()
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("android", str(raised.exception))
        self.assertFalse((self.repo / "spec").exists())
        self.assertFalse((self.repo / "ios").exists())

    def test_missing_config_is_an_error(self):
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("multipla.json", str(raised.exception))

    def test_platform_without_template_is_an_error(self):
        self.config(platforms={"windows": {}})
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("windows", str(raised.exception))

    def test_name_must_give_a_valid_target(self):
        self.config(name="123")
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("name", str(raised.exception))

    def test_missing_platform_field_is_an_error(self):
        self.config(platforms={"ios": {"bundle_id": "com.example.spesa"}})
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("min_os", str(raised.exception))

    def test_config_with_wrong_shape_is_an_error(self):
        for config in ([], {"name": "La Spesa", "platforms": []},
                       {"name": "La Spesa", "platforms": "ios"}):
            with self.subTest(config=config):
                write(self.repo / "multipla.json", json.dumps(config))
                with self.assertRaises(s.ScaffoldError) as raised:
                    self.run_scaffold()
                self.assertIn("multipla.json", str(raised.exception))
                self.assertNotIn("lists no platforms", str(raised.exception))

    def test_keeps_crlf_line_endings(self):
        self.config()
        template = self.templates / "android" / "gradlew.bat"
        template.write_bytes(b"@rem __APP_NAME__\r\nexit\r\n")
        self.run_scaffold()
        self.assertEqual(
            (self.repo / "android" / "gradlew.bat").read_bytes(),
            b"@rem La Spesa\r\nexit\r\n",
        )

    def test_platform_settings_must_be_an_object(self):
        self.config(platforms={"ios": None})
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("ios", str(raised.exception))

    def test_a_platform_without_pack_or_contract_is_an_error(self):
        self.config(platforms={"ios": CONFIG["platforms"]["ios"], "macos": {}})
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("no pack", str(raised.exception))
        self.assertIn("macos", str(raised.exception))
        self.assertFalse((self.repo / "spec").exists())

    def test_a_platform_without_a_pack_gets_no_folder(self):
        self.config(platforms={"ios": CONFIG["platforms"]["ios"], "windows": WINDOWS})
        self.assertEqual(self.run_scaffold(), ["spec", "ios"])
        self.assertFalse((self.repo / "windows").exists())

    def test_an_app_may_have_no_pack_at_all(self):
        self.config(platforms={"windows": WINDOWS})
        self.assertEqual(self.run_scaffold(), ["spec"])

    def test_a_contract_on_a_key_that_has_a_pack_skips_the_template(self):
        own = json.loads(json.dumps(WINDOWS).replace("windows/", "ios/"))
        self.config(platforms={"ios": own})
        self.assertEqual(self.run_scaffold(), ["spec"])
        self.assertFalse((self.repo / "ios").exists())

    def test_the_folder_of_a_platform_without_a_pack_may_already_exist(self):
        self.config(platforms={"windows": WINDOWS})
        (self.repo / "windows").mkdir()
        self.assertEqual(self.run_scaffold(), ["spec"])

    def test_a_broken_contract_is_an_error_and_writes_nothing(self):
        broken = json.loads(json.dumps(WINDOWS))
        broken["contract"]["results_format"] = "trx"
        self.config(platforms={"ios": CONFIG["platforms"]["ios"], "windows": broken})
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("platforms.windows.contract.results_format", str(raised.exception))
        self.assertFalse((self.repo / "spec").exists())
        self.assertFalse((self.repo / "ios").exists())

    def test_a_configuration_written_before_the_catalog_still_works(self):
        config = dict(json.loads(json.dumps(CONFIG)), product="mobile")
        del config["conversation_language"]
        write(self.repo / "multipla.json", json.dumps(config))
        self.assertEqual(self.run_scaffold(), ["spec", "ios", "android"])

    def test_spec_is_not_a_platform(self):
        self.config(platforms={"spec": {}})
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("spec", str(raised.exception))
        self.assertFalse((self.repo / "spec").exists())

    def test_accented_letters_keep_their_base_letter(self):
        self.config(name="Caffè Bar")
        self.run_scaffold()
        self.assertTrue((self.repo / "ios" / "App" / "CaffeBarApp.swift").is_file())
        self.assertEqual(self.read("spec/product.md"), "# Caffè Bar (it)\n")

    def test_name_with_unsafe_characters_is_an_error(self):
        self.config(name="Tom & Jerry")
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("name", str(raised.exception))

    def test_application_id_with_a_keyword_segment_is_an_error(self):
        self.config(platforms={
            "android": dict(CONFIG["platforms"]["android"], application_id="in.example.app"),
        })
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("application_id", str(raised.exception))
        self.assertIn("'in'", str(raised.exception))
        self.assertFalse((self.repo / "android").exists())

    def test_application_id_needs_two_valid_segments(self):
        for value in ("app", "com.my-company.app", "com.1x.app"):
            with self.subTest(value=value):
                self.config(platforms={
                    "android": dict(CONFIG["platforms"]["android"], application_id=value),
                })
                with self.assertRaises(s.ScaffoldError) as raised:
                    self.run_scaffold()
                self.assertIn("application_id", str(raised.exception))

    def test_bundle_id_must_be_reverse_dns(self):
        for value in ("app", "com.my_company.app", "com..app"):
            with self.subTest(value=value):
                self.config(platforms={"ios": dict(CONFIG["platforms"]["ios"], bundle_id=value)})
                with self.assertRaises(s.ScaffoldError) as raised:
                    self.run_scaffold()
                self.assertIn("bundle_id", str(raised.exception))


class FieldChecksTest(unittest.TestCase):
    def test_every_field_of_every_available_platform_has_a_check(self):
        self.assertEqual(
            {key: set(fields) for key, fields in s.PLATFORM_FIELDS.items()},
            {key: set(checks) for key, checks in s.FIELD_CHECKS.items()},
        )


class CliCase(ScaffoldCase):
    def run_cli(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = s.main([str(self.repo), "--templates", str(self.templates)])
        return code, out.getvalue(), err.getvalue()


class CliTest(CliCase):
    def test_success_exits_zero_and_lists_folders(self):
        self.config()
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("spec, ios, android", out)

    def test_platforms_without_a_pack_are_listed_for_the_bootstrap(self):
        self.config(platforms={"ios": CONFIG["platforms"]["ios"], "windows": WINDOWS})
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("created: spec, ios\n", out)
        self.assertIn("to bootstrap: windows\n", out)

    def test_nothing_to_bootstrap_is_not_reported(self):
        self.config()
        _, out, _ = self.run_cli()
        self.assertNotIn("to bootstrap", out)

    def test_a_language_with_a_template_is_not_reported(self):
        self.config()
        _, out, _ = self.run_cli()
        self.assertNotIn("spec template", out)

    def test_a_language_without_a_template_is_reported(self):
        self.config(spec_language="fr")
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("spec template: en, because there is none for 'fr'", out)

    def test_error_exits_two(self):
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("multipla.json", err)

    def test_io_error_exits_two(self):
        self.config()
        (self.templates / "ios" / "dangling").symlink_to(self.templates / "nowhere")
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("scaffold: ", err)


class ConfigValuesTest(CliCase):
    """Bad values are refused with exit code 2 before anything is written."""

    def platform(self, key, **changes):
        self.config(platforms={key: dict(CONFIG["platforms"][key], **changes)})

    def run_once(self):
        """Run the CLI, then empty the repository so that the next value starts clean."""
        code, _, err = self.run_cli()
        created = [name for name in ("spec", "ios", "android") if (self.repo / name).exists()]
        for name in created:
            shutil.rmtree(str(self.repo / name))
        return code, err, created

    def assert_rejected(self, field):
        code, err, created = self.run_once()
        self.assertEqual((code, created), (2, []))
        self.assertIn(field, err)

    def assert_accepted(self):
        code, err, _ = self.run_once()
        self.assertEqual((code, err), (0, ""))

    def test_name_must_be_a_non_empty_string(self):
        for value in (None, "", "  ", 5, ["La Spesa"]):
            with self.subTest(value=value):
                self.config(name=value)
                self.assert_rejected("name must be a non-empty string")

    def test_spec_language_must_be_a_two_letter_code(self):
        for value in ("", "IT", "ita", "it\n", "..", None, 5):
            with self.subTest(value=value):
                self.config(spec_language=value)
                self.assert_rejected("spec_language")

    def test_agent_skills_are_checked_before_anything_is_written(self):
        self.config(agent_skills=[{"name": "superpowers:test-driven-development"}])
        self.assert_rejected("agent_skills[0].when")

    def test_agent_skills_are_accepted(self):
        self.config(agent_skills=[{"name": "superpowers:test-driven-development", "when": "always"}])
        self.assert_accepted()

    def test_conversation_language_must_be_a_two_letter_code(self):
        for value in ("", "IT", "ita", "it\n", "..", None, 5):
            with self.subTest(value=value):
                self.config(conversation_language=value)
                self.assert_rejected("conversation_language")

    def test_the_two_languages_may_differ(self):
        self.config(conversation_language="it", spec_language="en")
        self.assert_accepted()

    def test_min_os_must_be_a_supported_version(self):
        for value in (None, "", "abc", "16.4", "18.", "18.0.0.0", "18.0\n", 18.0):
            with self.subTest(value=value):
                self.platform("ios", min_os=value)
                self.assert_rejected("platforms.ios.min_os")

    def test_min_os_accepts_versions_from_17(self):
        for value in ("17", "17.0", "18.2.1", "26.0"):
            with self.subTest(value=value):
                self.platform("ios", min_os=value)
                self.assert_accepted()

    def test_min_sdk_must_be_an_integer_from_21_to_36(self):
        for value in (None, "", "abc", 20, 37, "20", "37", 26.5, "26.0", True, "-26"):
            with self.subTest(value=value):
                self.platform("android", min_sdk=value)
                self.assert_rejected("platforms.android.min_sdk")

    def test_min_sdk_accepts_integers_and_digits(self):
        for value in (21, 36, "26"):
            with self.subTest(value=value):
                self.platform("android", min_sdk=value)
                self.assert_accepted()

    def test_device_names_must_be_safe_in_a_shell_script(self):
        values = (None, "", "  ", 17, 'iPhone"; echo $(id) #', "a`id`", "a\\b", "a\nb", "a,b")
        for key, field in (("ios", "simulator"), ("android", "avd")):
            for value in values:
                with self.subTest(field=field, value=value):
                    self.platform(key, **{field: value})
                    self.assert_rejected("platforms.%s.%s" % (key, field))

    def test_device_names_accept_real_names(self):
        for value in ("iPhone SE (3rd generation)", "iPad Pro 13-inch (M4)", "Pixel_9_API_36.1"):
            for key, field in (("ios", "simulator"), ("android", "avd")):
                with self.subTest(field=field, value=value):
                    self.platform(key, **{field: value})
                    self.assert_accepted()


if __name__ == "__main__":
    unittest.main()
