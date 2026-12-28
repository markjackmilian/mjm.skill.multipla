from __future__ import annotations

import contextlib
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
import unittest.mock
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import traceability as t  # noqa: E402


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CONFIG = {
    "product": "mobile",
    "name": "Spesa",
    "spec_language": "it",
    "platforms": {
        "ios": {"bundle_id": "com.example.spesa", "min_os": "18.0", "simulator": "iPhone 17"},
        "android": {"application_id": "com.example.spesa", "min_sdk": 26, "avd": "Pixel_9_API_36"},
    },
}

FEATURE = """# F-001 Lista della spesa

## Regole
- Un elemento ha un nome non vuoto.

## Schermate
### Lista
- Contenuto: elenco `items.list`.

## Scenari
### SC-001 L'app si avvia
- Dati: installazione pulita
- Quando: avvio l'app
- Allora: `app.root` è visibile

### SC-002 Aggiungere un elemento
- Dati: nessun elemento
- Quando: tocco `items.add`
- Allora: `items.list` contiene "Latte"
"""

IOS_TESTS = """import XCTest

final class ListUITests: XCTestCase {
    func makeApp() -> XCUIApplication { XCUIApplication() }

    @MainActor
    func test_SC001_appLaunches() {
    }

    @MainActor
    func test_SC002_addItem() throws {
    }
}
"""

ANDROID_TESTS = """package com.example.spesa

class ListTest {
    private fun helper() {}

    @Test
    fun sc001_appLaunches() {
    }

    @Test fun sc002_addItem() {
    }
}
"""


class RepoCase(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)

    def config(self, **changes):
        config = json.loads(json.dumps(CONFIG))
        config.update(changes)
        write(self.repo / "multipla.json", json.dumps(config))

    def feature(self, text=FEATURE, name="F-001-lista.md"):
        write(self.repo / "spec" / "features" / name, text)

    def ios_tests(self, text=IOS_TESTS):
        write(self.repo / "ios" / "UITests" / "ListUITests.swift", text)

    def android_tests(self, text=ANDROID_TESTS):
        write(
            self.repo / "android" / "app" / "src" / "androidTest" / "java"
            / "com" / "example" / "spesa" / "ListTest.kt",
            text,
        )

    def ios_results(self, outcomes):
        """outcomes: test name -> "Passed" | "Failed" | "Skipped"."""
        cases = [
            {"name": name + "()", "nodeType": "Test Case", "result": result}
            for name, result in outcomes.items()
        ]
        tree = {
            "testNodes": [
                {
                    "name": "Spesa",
                    "nodeType": "Test Plan",
                    "result": "Passed",
                    "children": [
                        {
                            "name": "SpesaUITests",
                            "nodeType": "UI test bundle",
                            "children": [
                                {"name": "ListUITests", "nodeType": "Test Suite", "children": cases}
                            ],
                        }
                    ],
                }
            ]
        }
        write(self.repo / "ios" / "build" / "test-results.json", json.dumps(tree))

    def android_results(self, outcomes, file="TEST-pixel.xml"):
        """outcomes: test name -> "pass" | "fail" | "skip"."""
        inner = {"pass": "", "fail": "<failure>boom</failure>", "skip": "<skipped/>"}
        body = "".join(
            '<testcase name="%s" classname="com.example.spesa.ListTest">%s</testcase>'
            % (name, inner[result])
            for name, result in outcomes.items()
        )
        write(
            self.repo / "android" / "app" / "build" / "outputs" / "androidTest-results"
            / "connected" / "debug" / file,
            '<?xml version="1.0"?><testsuite name="x">%s</testsuite>' % body,
        )

    def green_repo(self):
        self.config()
        self.feature()
        self.ios_tests()
        self.android_tests()
        self.ios_results({"test_SC001_appLaunches": "Passed", "test_SC002_addItem": "Passed"})
        self.android_results({"sc001_appLaunches": "pass", "sc002_addItem": "pass"})


class ParseScenariosTest(RepoCase):
    def test_reads_ids_and_titles_in_order(self):
        self.feature()
        scenarios = t.parse_scenarios(self.repo)
        self.assertEqual(
            [(s.id, s.title) for s in scenarios],
            [("SC-001", "L'app si avvia"), ("SC-002", "Aggiungere un elemento")],
        )
        self.assertEqual(scenarios[0].file, "F-001-lista.md")
        self.assertIsNone(scenarios[0].platforms)

    def test_ignores_headings_that_are_not_scenarios(self):
        self.feature()
        self.assertNotIn("Lista", [s.title for s in t.parse_scenarios(self.repo)])

    def test_reads_platform_restriction_in_both_languages(self):
        self.feature(
            "## Scenari\n"
            "### SC-007 Rotazione\n- Piattaforme: android\n- Quando: ruoto\n\n"
            "### SC-008 Widget\n- Platforms: iOS, Android\n"
        )
        by_id = {s.id: s for s in t.parse_scenarios(self.repo)}
        self.assertEqual(by_id["SC-007"].platforms, {"android"})
        self.assertEqual(by_id["SC-008"].platforms, {"ios", "android"})

    def test_restriction_after_another_heading_does_not_apply(self):
        self.feature("### SC-001 Avvio\n- Quando: avvio\n\n## Note\n- Piattaforme: android\n")
        self.assertIsNone(t.parse_scenarios(self.repo)[0].platforms)

    def test_duplicate_id_is_an_error(self):
        self.feature()
        self.feature("### SC-002 Doppione\n", name="F-002-altro.md")
        with self.assertRaises(t.TraceError) as raised:
            t.parse_scenarios(self.repo)
        self.assertIn("SC-002", str(raised.exception))

    def test_scenario_id_must_have_three_digits(self):
        self.feature("### SC-12 Titolo\n")
        with self.assertRaises(t.TraceError) as raised:
            t.parse_scenarios(self.repo)
        self.assertIn("SC-12", str(raised.exception))

    def test_scenario_heading_needs_a_title(self):
        self.feature("### SC-003\n")
        with self.assertRaises(t.TraceError):
            t.parse_scenarios(self.repo)

    def test_scenario_heading_must_be_level_three(self):
        self.feature("## SC-004 Titolo\n")
        with self.assertRaises(t.TraceError):
            t.parse_scenarios(self.repo)

    def test_near_miss_scenario_headings_are_errors(self):
        for heading in ("###SC-002 a", "### sc-003 b", "### SC 004 c", " ### SC-005 d"):
            with self.subTest(heading=heading):
                self.feature("### SC-001 Avvio\n\n%s\n" % heading)
                with self.assertRaises(t.TraceError) as raised:
                    t.parse_scenarios(self.repo)
                self.assertIn(heading.strip(), str(raised.exception))

    def test_headings_that_only_start_with_sc_are_not_scenarios(self):
        self.feature("### SC-001 Avvio\n\n## Scenari\n### Schermata 2\n### Scale 1:2\n")
        self.assertEqual([s.id for s in t.parse_scenarios(self.repo)], ["SC-001"])

    def test_reads_feature_files_in_subfolders(self):
        self.feature()
        self.feature("### SC-003 Altro\n", name="lista/F-002-altro.md")
        self.assertEqual(
            [(s.id, s.file) for s in t.parse_scenarios(self.repo)][-1],
            ("SC-003", "lista/F-002-altro.md"),
        )

    def test_no_features_folder_gives_no_scenarios(self):
        self.assertEqual(t.parse_scenarios(self.repo), [])


class FindTestsTest(RepoCase):
    def test_ios_finds_test_functions_and_their_scenario(self):
        self.ios_tests(
            IOS_TESTS
            + "\nfinal class Other: XCTestCase {\n    func testWithoutScenario() {}\n}\n"
        )
        self.assertEqual(
            t.find_tests(self.repo, t.PLATFORMS["ios"]),
            {
                "test_SC001_appLaunches": "SC-001",
                "test_SC002_addItem": "SC-002",
                "testWithoutScenario": None,
            },
        )

    def test_android_finds_annotated_functions_only(self):
        self.android_tests(
            ANDROID_TESTS
            + "\nclass Other {\n    @Test\n    fun withoutScenario() {\n    }\n}\n"
        )
        self.assertEqual(
            t.find_tests(self.repo, t.PLATFORMS["android"]),
            {
                "sc001_appLaunches": "SC-001",
                "sc002_addItem": "SC-002",
                "withoutScenario": None,
            },
        )

    def test_scenario_id_needs_a_boundary(self):
        self.android_tests("@Test\nfun desc001_isNotAnId() {}\n")
        self.assertEqual(
            t.find_tests(self.repo, t.PLATFORMS["android"]), {"desc001_isNotAnId": None}
        )

    def test_android_accepts_annotation_arguments_and_modifiers(self):
        self.android_tests(
            "@Test(timeout = 5000)\nfun sc001_a() {}\n\n"
            "@Test\npublic fun sc002_b() {}\n\n"
            "@Test // note\ninternal fun sc003_c() {}\n"
        )
        self.assertEqual(
            t.find_tests(self.repo, t.PLATFORMS["android"]),
            {"sc001_a": "SC-001", "sc002_b": "SC-002", "sc003_c": "SC-003"},
        )

    def test_ios_ignores_commented_out_tests(self):
        self.ios_tests(
            "// func test_SC001_a() {}\n/*\nfunc test_SC002_b() {}\n*/\nfunc test_SC003_c() {}\n"
        )
        self.assertEqual(
            t.find_tests(self.repo, t.PLATFORMS["ios"]), {"test_SC003_c": "SC-003"}
        )

    def test_ios_helpers_with_parameters_are_not_tests(self):
        self.ios_tests(
            "func testData(n: Int) -> [Int] { [] }\n"
            "func test_SC001_a() {}\nfunc test_SC002_b( ) async throws {}\n"
        )
        self.assertEqual(
            t.find_tests(self.repo, t.PLATFORMS["ios"]),
            {"test_SC001_a": "SC-001", "test_SC002_b": "SC-002"},
        )

    def test_android_ignores_commented_out_tests(self):
        self.android_tests(
            "// @Test\n// fun sc001_a() {}\n/* @Test fun sc002_b() {} */\n@Test\nfun sc003_c() {}\n"
        )
        self.assertEqual(
            t.find_tests(self.repo, t.PLATFORMS["android"]), {"sc003_c": "SC-003"}
        )

    def test_no_test_folder_gives_no_tests(self):
        self.assertEqual(t.find_tests(self.repo, t.PLATFORMS["ios"]), {})


class ReadResultsTest(RepoCase):
    def test_ios_outcomes(self):
        self.ios_results(
            {
                "test_SC001_appLaunches": "Passed",
                "test_SC002_addItem": "Failed",
                "test_SC003_other": "Skipped",
            }
        )
        self.assertEqual(
            t.read_results(self.repo, t.PLATFORMS["ios"]),
            {
                "test_SC001_appLaunches": t.PASS,
                "test_SC002_addItem": t.FAIL,
                "test_SC003_other": t.NOT_RUN,
            },
        )

    def test_android_outcomes(self):
        self.android_results(
            {"sc001_appLaunches": "pass", "sc002_addItem": "fail", "sc003_other": "skip"}
        )
        self.assertEqual(
            t.read_results(self.repo, t.PLATFORMS["android"]),
            {"sc001_appLaunches": t.PASS, "sc002_addItem": t.FAIL, "sc003_other": t.NOT_RUN},
        )

    def test_missing_results_are_empty(self):
        self.assertEqual(t.read_results(self.repo, t.PLATFORMS["ios"]), {})
        self.assertEqual(t.read_results(self.repo, t.PLATFORMS["android"]), {})

    def test_failure_wins_when_a_test_name_repeats(self):
        self.android_results({"sc001_appLaunches": "pass"}, file="TEST-a.xml")
        self.android_results({"sc001_appLaunches": "fail"}, file="TEST-b.xml")
        self.assertEqual(t.read_results(self.repo, t.PLATFORMS["android"]), {"sc001_appLaunches": t.FAIL})

    def test_broken_result_file_is_an_error(self):
        write(self.repo / "ios" / "build" / "test-results.json", "{not json")
        with self.assertRaises(t.TraceError):
            t.read_results(self.repo, t.PLATFORMS["ios"])

    def test_result_file_with_wrong_shape_is_an_error(self):
        write(self.repo / "ios" / "build" / "test-results.json", "[]")
        with self.assertRaises(t.TraceError):
            t.read_results(self.repo, t.PLATFORMS["ios"])


class MatrixTest(RepoCase):
    def cells(self):
        return {scenario.id: cells for scenario, cells in t.build_matrix(self.repo).rows}

    def test_all_green(self):
        self.green_repo()
        self.assertTrue(t.build_matrix(self.repo).ok)
        self.assertEqual(self.cells()["SC-002"], {"ios": t.PASS, "android": t.PASS})

    def test_missing_test_on_one_platform(self):
        self.green_repo()
        self.android_tests("@Test\nfun sc001_appLaunches() {}\n")
        self.assertEqual(self.cells()["SC-002"], {"ios": t.PASS, "android": t.MISSING})
        self.assertFalse(t.build_matrix(self.repo).ok)

    def test_failed_test(self):
        self.green_repo()
        self.ios_results({"test_SC001_appLaunches": "Passed", "test_SC002_addItem": "Failed"})
        self.assertEqual(self.cells()["SC-002"], {"ios": t.FAIL, "android": t.PASS})
        self.assertFalse(t.build_matrix(self.repo).ok)

    def test_test_without_result_is_not_run(self):
        self.green_repo()
        self.android_results({"sc001_appLaunches": "pass"})
        self.assertEqual(self.cells()["SC-002"], {"ios": t.PASS, "android": t.NOT_RUN})
        self.assertFalse(t.build_matrix(self.repo).ok)

    def test_restricted_scenario_is_not_applicable_elsewhere(self):
        self.green_repo()
        self.feature("### SC-007 Rotazione\n- Piattaforme: android\n", name="F-002-rotazione.md")
        self.android_tests(
            ANDROID_TESTS + "\nclass RotationTest {\n    @Test\n    fun sc007_rotation() {\n    }\n}\n"
        )
        self.android_results(
            {"sc001_appLaunches": "pass", "sc002_addItem": "pass", "sc007_rotation": "pass"}
        )
        self.assertEqual(
            self.cells()["SC-007"], {"ios": t.NOT_APPLICABLE, "android": t.PASS}
        )
        self.assertTrue(t.build_matrix(self.repo).ok)

    def test_test_of_unknown_scenario_is_an_orphan(self):
        self.green_repo()
        self.ios_tests(
            IOS_TESTS + "\nfinal class Old: XCTestCase {\n    func test_SC099_removed() {}\n}\n"
        )
        matrix = t.build_matrix(self.repo)
        self.assertEqual(matrix.orphans, {"ios": ["test_SC099_removed"], "android": []})
        self.assertFalse(matrix.ok)

    def test_test_of_non_applicable_scenario_is_an_orphan(self):
        self.green_repo()
        self.feature("### SC-007 Rotazione\n- Piattaforme: android\n", name="F-002-rotazione.md")
        self.ios_tests(
            IOS_TESTS + "\nfinal class Rot: XCTestCase {\n    func test_SC007_rotation() {}\n}\n"
        )
        self.assertEqual(t.build_matrix(self.repo).orphans["ios"], ["test_SC007_rotation"])

    def test_only_active_platforms_are_columns(self):
        self.green_repo()
        self.config(platforms={"ios": CONFIG["platforms"]["ios"]})
        matrix = t.build_matrix(self.repo)
        self.assertEqual([p.key for p in matrix.platforms], ["ios"])
        self.assertEqual(self.cells()["SC-001"], {"ios": t.PASS})

    def test_unknown_platform_is_an_error(self):
        self.green_repo()
        self.config(platforms={"windows": {}})
        with self.assertRaises(t.TraceError) as raised:
            t.build_matrix(self.repo)
        self.assertIn("windows", str(raised.exception))

    def test_a_platform_without_pack_or_contract_is_an_error(self):
        self.green_repo()
        self.config(platforms={"ios": CONFIG["platforms"]["ios"], "macos": {}})
        with self.assertRaises(t.TraceError) as raised:
            t.build_matrix(self.repo)
        self.assertIn("no pack", str(raised.exception))

    def test_restriction_to_unknown_platform_is_an_error(self):
        self.green_repo()
        self.feature("### SC-007 Rotazione\n- Piattaforme: andriod\n", name="F-002-rotazione.md")
        with self.assertRaises(t.TraceError) as raised:
            t.build_matrix(self.repo)
        self.assertIn("SC-007", str(raised.exception))
        self.assertIn("andriod", str(raised.exception))

    def test_restriction_to_no_platform_of_the_app_is_an_error(self):
        """A row that is not applicable everywhere would be green with no test at all."""
        self.green_repo()
        self.config(platforms={"ios": CONFIG["platforms"]["ios"]})
        self.feature("### SC-007 Rotazione\n- Piattaforme: android\n", name="F-002-rotazione.md")
        with self.assertRaises(t.TraceError) as raised:
            t.build_matrix(self.repo)
        self.assertIn("SC-007", str(raised.exception))
        self.assertIn("no platform of this app", str(raised.exception))

    def test_empty_restriction_is_an_error(self):
        self.green_repo()
        self.feature("### SC-007 Rotazione\n- Piattaforme: ,\n", name="F-002-rotazione.md")
        with self.assertRaises(t.TraceError) as raised:
            t.build_matrix(self.repo)
        self.assertIn("SC-007", str(raised.exception))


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

WINDOWS_TESTS = """namespace Spesa.Tests;

public class ListTests
{
    [Fact]
    public void Sc001_AppLaunches() { }

    [Fact]
    public void Sc002_AddItem() { }

    private void Helper() { }
}
"""


class OwnContractTest(RepoCase):
    """A platform without a pack is a column like any other."""

    def setUp(self):
        super().setUp()
        self.green_repo()
        self.config(platforms=dict(CONFIG["platforms"], windows=WINDOWS))

    def windows_tests(self, text=WINDOWS_TESTS):
        write(self.repo / "windows" / "Tests" / "ListTests.cs", text)

    def windows_results(self, outcomes):
        """outcomes: reported test name -> "pass" | "fail"."""
        inner = {"pass": "", "fail": "<failure>boom</failure>"}
        body = "".join(
            '<testcase name="%s">%s</testcase>' % (name, inner[result])
            for name, result in outcomes.items()
        )
        write(
            self.repo / "windows" / "build" / "results" / "TEST-windows.xml",
            '<?xml version="1.0"?><testsuite name="x">%s</testsuite>' % body,
        )

    def column(self):
        matrix = t.build_matrix(self.repo)
        self.assertEqual([p.key for p in matrix.platforms], ["ios", "android", "windows"])
        return {scenario.id: cells["windows"] for scenario, cells in matrix.rows}, matrix

    def test_without_tests_every_scenario_is_missing(self):
        cells, matrix = self.column()
        self.assertEqual(cells, {"SC-001": t.MISSING, "SC-002": t.MISSING})
        self.assertFalse(matrix.ok)

    def test_tests_without_results_are_not_run(self):
        self.windows_tests()
        cells, _ = self.column()
        self.assertEqual(cells, {"SC-001": t.NOT_RUN, "SC-002": t.NOT_RUN})

    def test_green_when_the_results_use_the_names_of_the_tests(self):
        self.windows_tests()
        self.windows_results({"Sc001_AppLaunches": "pass", "Sc002_AddItem": "pass"})
        cells, matrix = self.column()
        self.assertEqual(cells, {"SC-001": t.PASS, "SC-002": t.PASS})
        self.assertTrue(matrix.ok)

    def test_results_may_put_the_class_in_front_of_the_name(self):
        self.windows_tests()
        self.windows_results(
            {
                "Spesa.Tests.ListTests.Sc001_AppLaunches": "pass",
                "Spesa.Tests.ListTests.Sc002_AddItem": "fail",
            }
        )
        cells, _ = self.column()
        self.assertEqual(cells, {"SC-001": t.PASS, "SC-002": t.FAIL})

    def test_a_longer_name_is_not_the_same_test(self):
        self.windows_tests()
        self.windows_results({"Sc001_AppLaunchesTwice": "pass", "Sc002_AddItem": "pass"})
        cells, _ = self.column()
        self.assertEqual(cells["SC-001"], t.NOT_RUN)

    def test_a_test_found_by_the_pattern_without_a_scenario_is_an_orphan(self):
        self.windows_tests(WINDOWS_TESTS.replace("private void Helper", "public void Helper"))
        _, matrix = self.column()
        self.assertEqual(matrix.orphans["windows"], ["Helper"])

    def test_a_scenario_can_be_restricted_to_it(self):
        self.feature("### SC-007 Finestre\n- Piattaforme: windows\n", name="F-002-finestre.md")
        matrix = t.build_matrix(self.repo)
        cells = {scenario.id: cells for scenario, cells in matrix.rows}["SC-007"]
        self.assertEqual(
            cells, {"ios": t.NOT_APPLICABLE, "android": t.NOT_APPLICABLE, "windows": t.MISSING}
        )

    def test_the_name_is_the_group_that_matched(self):
        pattern = "test\\((?:'([^']+)'|\"([^\"]+)\")"
        contract = dict(WINDOWS["contract"], tests="windows/tests/*.ts", test_name=pattern)
        self.config(platforms={"windows": dict(WINDOWS, contract=contract)})
        write(self.repo / "windows" / "tests" / "list.spec.ts",
              "test('SC-001 launches', () => {});\ntest(\"SC-002 adds\", () => {});\n")
        platform = t.active_platforms(t.load_config(self.repo))[0]
        self.assertEqual(
            t.find_tests(self.repo, platform),
            {"SC-001 launches": "SC-001", "SC-002 adds": "SC-002"},
        )

    def test_the_id_may_follow_a_lowercase_word(self):
        for name, expected in [
            ("testSC001Launch", "SC-001"), ("TestSC001Launch", "SC-001"),
            ("Sc001_Launch", "SC-001"), ("test_sc_001_launch", "SC-001"),
            ("desc001_isNotAnId", None), ("DESC001", None), ("miscSc001", None),
        ]:
            with self.subTest(name=name):
                match = t.TEST_SCENARIO_ID.search(name)
                self.assertEqual("SC-" + match.group(1) if match else None, expected)

    def test_the_name_of_a_test_may_be_a_sentence_with_the_id(self):
        contract = dict(
            WINDOWS["contract"], tests="windows/tests/*.ts", test_name="test\\('([^']+)'"
        )
        self.config(platforms={"windows": dict(WINDOWS, contract=contract)})
        write(self.repo / "windows" / "tests" / "list.spec.ts",
              "test('SC-001 the app launches', async () => {});\n"
              "// test('SC-002 add an item', async () => {});\n"
              "test('SC-002 add an item', async () => {});\n")
        self.windows_results(
            {"list.spec.ts \u203a SC-001 the app launches": "pass", "SC-002 add an item": "pass"}
        )
        matrix = t.build_matrix(self.repo)
        self.assertEqual(
            {scenario.id: cells["windows"] for scenario, cells in matrix.rows},
            {"SC-001": t.PASS, "SC-002": t.PASS},
        )


class CliCase(RepoCase):
    def run_cli(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = t.main([str(self.repo), *arguments])
        return code, out.getvalue(), err.getvalue()


class CliTest(CliCase):
    def report(self):
        return (self.repo / "trace" / "report.md").read_text(encoding="utf-8")

    def test_green_exits_zero_and_writes_the_report(self):
        self.green_repo()
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("| Scenario | iOS | Android |", self.report())
        self.assertIn("| SC-002 Aggiungere un elemento | passa | passa |", self.report())
        self.assertIn("**Risultato: allineato**", self.report())
        self.assertIn("| SC-002 Aggiungere un elemento | passa | passa |", out)

    def test_misaligned_exits_one(self):
        self.green_repo()
        self.android_results({"sc001_appLaunches": "pass", "sc002_addItem": "fail"})
        code, _, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("| SC-002 Aggiungere un elemento | passa | fallisce |", self.report())
        self.assertIn("**Risultato: non allineato**", self.report())

    def test_orphans_are_listed(self):
        self.green_repo()
        self.ios_tests(
            IOS_TESTS + "\nfinal class Old: XCTestCase {\n    func test_SC099_removed() {}\n}\n"
        )
        code, _, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("## Test senza scenario", self.report())
        self.assertIn("- iOS: `test_SC099_removed`", self.report())

    def test_english_labels(self):
        self.green_repo()
        self.config(spec_language="en")
        self.run_cli()
        self.assertIn("| SC-001 L'app si avvia | pass | pass |", self.report())
        self.assertIn("**Result: aligned**", self.report())

    def test_unknown_language_falls_back_to_english(self):
        self.green_repo()
        self.config(spec_language="fr")
        self.run_cli()
        self.assertIn("**Result: aligned**", self.report())

    def test_pipe_in_title_is_escaped(self):
        self.green_repo()
        self.feature("### SC-001 A | B\n### SC-002 Altro\n")
        self.run_cli()
        self.assertIn("| SC-001 A \\| B |", self.report())

    def test_missing_config_exits_two(self):
        self.feature()
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("multipla.json", err)

    def test_no_scenarios_exits_two(self):
        self.config()
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("no scenarios", err)

    def test_config_with_wrong_shape_exits_two(self):
        self.feature()
        write(self.repo / "multipla.json", "[]")
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("multipla.json", err)

    def test_error_removes_a_stale_report(self):
        self.green_repo()
        code, _, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertTrue((self.repo / "trace" / "report.md").is_file())
        (self.repo / "multipla.json").unlink()
        code, _, _ = self.run_cli()
        self.assertEqual(code, 2)
        self.assertFalse((self.repo / "trace" / "report.md").exists())


class OutdatedRunTest(CliCase):
    """Results older than the code say nothing about the code as it is now."""

    APP = "ios/App/ListView.swift"

    def setUp(self):
        super().setUp()
        self.green_repo()
        self.config(spec_language="en")
        write(self.repo / self.APP, "struct ListView {}\n")
        write(self.repo / "ios" / ".gitignore", "build/\n")
        self.git("init", "-q")
        self.git("add", ".")
        for path in self.repo.rglob("*"):
            self.age(path, 100)
        self.age(self.repo / "ios" / "build" / "test-results.json", 50)

    def git(self, *arguments):
        subprocess.run(["git", *arguments], cwd=str(self.repo), check=True, capture_output=True)

    def age(self, path, seconds):
        """Make a file as old as if it was written so many seconds ago."""
        moment = self.repo.stat().st_ctime - seconds
        os.utime(str(path), (moment, moment))

    def touch(self, relative, text="new\n"):
        write(self.repo / relative, text)

    def assert_outdated(self, *fragments):
        code, out, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("| SC-002 Aggiungere un elemento | outdated | pass |", out)
        self.assertIn("## Outdated", out)
        for fragment in fragments:
            self.assertIn(fragment, out)

    def assert_aligned(self):
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0, out)
        self.assertNotIn("utdated", out)

    def test_results_newer_than_the_code_count(self):
        self.assert_aligned()

    def test_app_code_changed_after_the_run(self):
        self.touch(self.APP)
        self.assert_outdated("- iOS: the last test run is older than `%s`" % self.APP)

    def test_a_new_file_counts_as_a_change(self):
        self.touch("ios/App/DetailView.swift")
        self.assert_outdated("`ios/App/DetailView.swift`")

    def test_test_code_changed_after_the_run(self):
        self.ios_tests()
        self.assert_outdated("`ios/UITests/ListUITests.swift`")

    def test_a_deleted_file_counts_as_a_change(self):
        (self.repo / self.APP).unlink()
        self.assert_outdated("`%s`" % self.APP)

    def test_a_deleted_folder_counts_as_a_change(self):
        (self.repo / self.APP).unlink()
        (self.repo / "ios" / "App").rmdir()
        self.assert_outdated("`%s`" % self.APP)

    def test_a_file_deleted_before_the_run_does_not(self):
        (self.repo / self.APP).unlink()
        self.age(self.repo / "ios" / "App", 80)
        self.assert_aligned()

    def test_a_failure_of_an_old_run_is_outdated_too(self):
        self.ios_results({"test_SC001_appLaunches": "Passed", "test_SC002_addItem": "Failed"})
        self.age(self.repo / "ios" / "build" / "test-results.json", 50)
        self.touch(self.APP)
        self.assert_outdated()

    def test_another_run_is_enough(self):
        self.touch(self.APP)
        self.age(self.repo / self.APP, 40)
        self.age(self.repo / "ios" / "build" / "test-results.json", 30)
        self.assert_aligned()

    def test_what_does_not_change_the_app_is_left_out(self):
        self.touch("ios/build/xcodebuild.log")  # ignored by git
        self.touch("ios/CLAUDE.md")  # an agent writes it after its last run
        self.touch("ios/.DS_Store")
        self.touch("ios/.idea/workspace.xml")
        self.assert_aligned()

    def test_results_and_logs_are_left_out_even_when_git_does_not_ignore_them(self):
        (self.repo / "ios" / ".gitignore").unlink()
        self.touch("ios/build/xcodebuild.log")
        self.assert_aligned()

    def test_the_oldest_file_of_a_run_decides(self):
        """An outcome left by an earlier run must not pass as one of the last run."""
        self.age(self.repo / "android/app/src/androidTest/java/com/example/spesa/ListTest.kt", 60)
        self.android_results({"sc003_other": "pass"}, file="TEST-new.xml")
        code, out, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("| SC-002 Aggiungere un elemento | pass | outdated |", out)

    def test_without_git_the_test_files_are_still_checked(self):
        with unittest.mock.patch.object(t.subprocess, "run", side_effect=OSError("no git")):
            self.assert_aligned()
            self.ios_tests()
            self.assert_outdated("`ios/UITests/ListUITests.swift`")

    def test_a_missing_test_stays_missing(self):
        self.ios_tests("func test_SC001_appLaunches() {}\n")
        _, out, _ = self.run_cli()
        self.assertIn("| SC-002 Aggiungere un elemento | missing | pass |", out)


class OutdatedScenarioTest(CliCase):
    """A test that passed for the old text of a scenario proves nothing about the new one."""

    def setUp(self):
        super().setUp()
        self.green_repo()
        self.config(spec_language="en")
        self.assertEqual(self.run_cli()[0], 0)

    def records(self):
        return json.loads((self.repo / "trace" / "confirmed.json").read_text(encoding="utf-8"))

    def reword(self):
        self.feature(FEATURE.replace('contiene "Latte"', 'contiene "LATTE"'))

    def row(self, out):
        return next(line for line in out.splitlines() if line.startswith("| SC-002"))

    def test_the_first_pass_records_the_text(self):
        records = self.records()
        self.assertEqual(sorted(records), ["SC-001", "SC-002"])
        self.assertEqual(sorted(records["SC-002"]), ["android", "ios"])

    def test_changed_text_makes_the_scenario_outdated(self):
        self.reword()
        code, out, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("| SC-001 L'app si avvia | pass | pass |", out)
        self.assertIn("| SC-002 Aggiungere un elemento | outdated | outdated |", out)
        self.assertIn("- iOS: the text of SC-002 changed after its test was written", out)

    def test_checking_or_running_the_tests_again_is_not_enough(self):
        self.reword()
        self.run_cli()
        self.ios_results({"test_SC001_appLaunches": "Passed", "test_SC002_addItem": "Passed"})
        code, out, _ = self.run_cli()
        self.assertEqual(code, 1)
        self.assertIn("outdated | outdated", self.row(out))

    def test_confirming_a_platform_leaves_the_others_outdated(self):
        self.reword()
        code, out, _ = self.run_cli("--confirm", "ios", "SC-002")
        self.assertEqual(code, 1)
        self.assertIn("| pass | outdated |", self.row(out))
        code, out, _ = self.run_cli("--confirm", "android", "SC-001", "SC-002")
        self.assertEqual(code, 0, out)

    def test_several_platforms_can_be_confirmed_at_once(self):
        self.reword()
        code, _, _ = self.run_cli("--confirm", "ios", "SC-002", "--confirm", "android", "SC-002")
        self.assertEqual(code, 0)

    def test_the_old_text_put_back_needs_no_confirmation(self):
        self.reword()
        self.run_cli()
        self.feature()
        self.assertEqual(self.run_cli()[0], 0)

    def test_title_spaces_and_restriction_are_not_the_behaviour(self):
        text = FEATURE.replace("### SC-002 Aggiungere", "### SC-002  Inserire")
        text = text.replace("- Dati: nessun elemento\n", "- Dati:  nessun elemento  \n\n")
        text = text.replace("- Quando: tocco", "- Piattaforme: ios, android\n- Quando: tocco")
        self.feature(text)
        self.assertEqual(self.run_cli()[0], 0)

    def test_a_test_that_does_not_pass_is_not_confirmed(self):
        self.reword()
        self.ios_results({"test_SC001_appLaunches": "Passed", "test_SC002_addItem": "Failed"})
        code, out, err = self.run_cli("--confirm", "ios", "SC-002")
        self.assertEqual(code, 1)
        self.assertIn("| fail | outdated |", self.row(out))
        self.assertIn("SC-002 on ios was not confirmed: fail", err)
        self.ios_results({"test_SC001_appLaunches": "Passed", "test_SC002_addItem": "Passed"})
        self.assertIn("| outdated | outdated |", self.row(self.run_cli()[1]))

    def test_a_new_test_needs_no_confirmation(self):
        """A test written after the text changed was written for the new text."""
        self.reword()
        self.ios_tests("func test_SC001_appLaunches() {}\n")
        self.ios_results({"test_SC001_appLaunches": "Passed"})
        self.run_cli()
        self.assertNotIn("ios", self.records()["SC-002"])
        self.ios_tests()
        self.ios_results({"test_SC001_appLaunches": "Passed", "test_SC002_addItem": "Passed"})
        self.assertIn("| pass | outdated |", self.row(self.run_cli()[1]))

    def test_a_scenario_taken_out_of_the_spec_is_forgotten(self):
        self.feature(FEATURE[: FEATURE.index("### SC-002")])
        self.run_cli()
        self.assertEqual(sorted(self.records()), ["SC-001"])

    def test_confirming_what_does_not_exist_is_an_error(self):
        for arguments in [("windows", "SC-002"), ("ios", "SC-099"), ("ios",)]:
            code, _, err = self.run_cli("--confirm", *arguments)
            self.assertEqual(code, 2, arguments)
            self.assertIn("--confirm", err)

    def test_broken_records_are_an_error(self):
        for text in ["{", "[]", '{"SC-001": "x"}', '{"SC-001": {"ios": 1}}']:
            write(self.repo / "trace" / "confirmed.json", text)
            code, _, err = self.run_cli()
            self.assertEqual(code, 2, text)
            self.assertIn("confirmed.json", err)

    def test_italian_labels(self):
        self.config()
        self.reword()
        _, out, _ = self.run_cli()
        self.assertIn("| superato | superato |", self.row(out))
        self.assertIn("## Superati", out)
        self.assertIn("- iOS: il testo di SC-002 \u00e8 cambiato dopo la scrittura del test", out)


class MalformedInputTest(CliCase):
    """Broken input exits with 2, names the culprit and leaves no stale report."""

    def setUp(self):
        super().setUp()
        self.green_repo()
        write(self.repo / "trace" / "report.md", "**Risultato: allineato**\n")

    def assert_rejected(self, *fragments):
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        for fragment in fragments:
            self.assertIn(fragment, err)
        self.assertFalse((self.repo / "trace" / "report.md").exists())

    def write_ios_results(self, document):
        write(self.repo / "ios" / "build" / "test-results.json", json.dumps(document))

    def test_platforms_null(self):
        self.config(platforms=None)
        self.assert_rejected("platforms in multipla.json must be a JSON object")

    def test_platforms_number(self):
        self.config(platforms=5)
        self.assert_rejected("platforms in multipla.json must be a JSON object")

    def test_platforms_list(self):
        self.config(platforms=[{"a": 1}])
        self.assert_rejected("platforms in multipla.json must be a JSON object")

    def test_test_nodes_null(self):
        self.write_ios_results({"testNodes": None})
        self.assert_rejected("test-results.json", "testNodes")

    def test_test_node_that_is_not_an_object(self):
        self.write_ios_results({"testNodes": ["x"]})
        self.assert_rejected("test-results.json")

    def test_children_that_are_not_a_list(self):
        self.write_ios_results({"testNodes": [{"nodeType": "Test Plan", "children": None}]})
        self.assert_rejected("test-results.json", "children")

    def test_nested_node_that_is_not_an_object(self):
        self.write_ios_results({"testNodes": [{"nodeType": "Test Plan", "children": [5]}]})
        self.assert_rejected("test-results.json")

    def test_test_result_that_is_not_a_string(self):
        self.write_ios_results({"testNodes": [{"nodeType": "Test Case", "result": []}]})
        self.assert_rejected("test-results.json", "result")

    def test_feature_file_that_is_not_utf8(self):
        path = self.repo / "spec" / "features" / "F-002-latin.md"
        path.write_bytes("### SC-003 Caffè\n".encode("latin-1"))
        self.assert_rejected("F-002-latin.md", "UTF-8")

    def test_test_source_that_is_not_utf8(self):
        path = self.repo / "ios" / "UITests" / "LatinUITests.swift"
        path.write_bytes("// Caffè\n".encode("latin-1"))
        self.assert_rejected("LatinUITests.swift", "UTF-8")

    def test_file_that_cannot_be_read(self):
        (self.repo / "spec" / "features" / "F-002-folder.md").mkdir()
        self.assert_rejected("F-002-folder.md")

    def test_report_that_cannot_be_written(self):
        (self.repo / "trace" / "report.md").unlink()
        (self.repo / "trace").rmdir()
        write(self.repo / "trace", "not a folder")
        self.assert_rejected("trace")


FIXTURES = Path(__file__).resolve().parent / "fixtures"


class RealResultsTest(RepoCase):
    def test_real_xcresult_sample(self):
        sample = (FIXTURES / "xcresult-smoke.json").read_text(encoding="utf-8")
        write(self.repo / "ios" / "build" / "test-results.json", sample)
        self.assertEqual(t.read_results(self.repo, t.PLATFORMS["ios"]), {"test_SC001_appLaunches": t.PASS})

    def test_real_junit_sample(self):
        sample = (FIXTURES / "junit-smoke.xml").read_text(encoding="utf-8")
        write(
            self.repo / "android" / "app" / "build" / "outputs" / "androidTest-results"
            / "connected" / "debug" / "TEST-real.xml",
            sample,
        )
        self.assertEqual(t.read_results(self.repo, t.PLATFORMS["android"]), {"sc001_appLaunches": t.PASS})


class CapturesTest(unittest.TestCase):
    def test_a_capture_is_what_a_run_writes_and_not_code(self):
        ios = t.PLATFORMS["ios"]
        self.assertFalse(t._is_app_or_test_code("ios/build/captures/cart.full.light.png", ios))
        self.assertTrue(t._is_app_or_test_code("ios/App/Assets.xcassets/cart.png", ios))


if __name__ == "__main__":
    unittest.main()
