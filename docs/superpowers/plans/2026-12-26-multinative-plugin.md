# Plugin multinative — piano di implementazione

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** costruire il plugin Claude Code `multinative`: due script (tracciabilità e scaffold), i template di specifica e dei progetti nativi iOS e Android, due agenti di piattaforma e quattro skill di orchestrazione.

**Architecture:** la parte deterministica sta in due script Python senza dipendenze, sviluppati con test. I template sono progetti nativi minimi con un solo scenario (`SC-001`) e vengono verificati eseguendoli davvero su simulatore ed emulatore. Skill e agenti sono file Markdown che richiamano gli script tramite `${CLAUDE_PLUGIN_ROOT}`.

**Tech Stack:** Python 3.9+ (solo libreria standard, `unittest`); Swift 6, SwiftUI, XCUITest, XcodeGen; Kotlin, Jetpack Compose, Compose UI Test, Gradle; formato plugin di Claude Code.

**Spec:** `docs/superpowers/specs/2026-12-26-multinative-design.md`

Questo piano copre solo il plugin (sottoprogetto 1 della specifica). La demo (sezione 9 della specifica) si esegue dopo, usando il plugin, ed è la verifica del comportamento di skill e agenti.

## Global Constraints

- Gli script girano con `/usr/bin/python3` 3.9.6: niente `match`, niente `X | Y` nelle annotazioni valutate a runtime, ogni file inizia con `from __future__ import annotations`. Solo libreria standard.
- Lo script di tracciabilità si chiama `traceability.py` (non `trace.py`: `trace` è un modulo della libreria standard).
- La configurazione del repo app è `multinative.json`.
- ID scenario: `SC-` + tre cifre nella specifica; nei nomi dei test `test_SC002_...` (iOS) e `sc002_...` (Android).
- Codici di uscita di `traceability.py`: 0 allineato, 1 non allineato, 2 errore del repository. Di `scaffold.py`: 0 riuscito, 2 errore.
- File del plugin (skill, agenti, README, codice, messaggi di commit) in inglese. Le etichette del report seguono `spec_language` (`en`, `it`).
- Negli agenti del plugin non usare `hooks`, `mcpServers`, `permissionMode`, `initialPrompt`: vengono ignorati.
- Agenti invocati con `subagent_type` `multinative:ios-swift` e `multinative:android-kotlin`.
- Versioni Android fissate a un insieme noto e compatibile: Gradle 8.14.3, AGP 8.13.0, Kotlin 2.2.20, Compose BOM 2025.09.00, `compileSdk` e `targetSdk` 36. Aggiornarle è fuori da questo piano.
- Il file `.xcodeproj` è generato da XcodeGen e non va mai salvato in git né modificato a mano.
- Macchina di riferimento: Xcode 27.3, simulatore `iPhone 17` (iOS 27.2), AVD `Pixel_9_API_36`, JDK 21, `ANDROID_HOME=/Users/mjm/Library/Android/sdk`, XcodeGen installato, Gradle non installato.
- Ogni commit termina con la riga `Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>`.

## File Structure

```
.claude-plugin/plugin.json            manifest del plugin
.claude-plugin/marketplace.json       il repo è il proprio marketplace
.gitignore
README.md
scripts/traceability.py               matrice scenari × piattaforme (sola lettura)
scripts/scaffold.py                   copia i template sostituendo i segnaposto
scripts/tests/test_traceability.py
scripts/tests/test_scaffold.py
scripts/tests/fixtures/               risultati reali catturati da simulatore ed emulatore
templates/spec/en/                    product.md, brand/tokens.json, features/F-001-app-launch.md
templates/spec/it/                    product.md, brand/tokens.json, features/F-001-avvio.md
templates/ios/                        project.yml, App/, UITests/, run-tests.sh, CLAUDE.md, .gitignore
templates/android/                    progetto Gradle, wrapper, run-tests.sh, CLAUDE.md, .gitignore
agents/ios-swift.md
agents/android-kotlin.md
skills/init/SKILL.md
skills/feature/SKILL.md
skills/fix/SKILL.md
skills/status/SKILL.md
```

Segnaposto usati nei template, nel contenuto e nei nomi di file e cartelle:

| Segnaposto | Valore | Esempio |
|---|---|---|
| `__APP_NAME__` | `name` | `La Spesa` |
| `__APP_TARGET__` | `name` ridotto a lettere e cifre | `LaSpesa` |
| `__BUNDLE_ID__` | `platforms.ios.bundle_id` | `com.example.spesa` |
| `__IOS_MIN_OS__` | `platforms.ios.min_os` | `18.0` |
| `__IOS_SIMULATOR__` | `platforms.ios.simulator` | `iPhone 17` |
| `__APPLICATION_ID__` | `platforms.android.application_id` | `com.example.spesa` |
| `__PACKAGE_PATH__` | `application_id` con `/` al posto di `.` | `com/example/spesa` |
| `__ANDROID_MIN_SDK__` | `platforms.android.min_sdk` | `26` |
| `__ANDROID_AVD__` | `platforms.android.avd` | `Pixel_9_API_36` |

---

### Task 1: Manifest del plugin

**Files:**
- Create: `.claude-plugin/plugin.json`
- Create: `.claude-plugin/marketplace.json`
- Create: `.gitignore`

**Interfaces:**
- Produces: nome del plugin `multinative`, marketplace `markjackmilian`. Le skill saranno `/multinative:<nome>`, gli agenti `multinative:<nome>`.

- [ ] **Step 1: Scrivere `.claude-plugin/plugin.json`**

```json
{
  "name": "multinative",
  "description": "Build and maintain the same app natively on several platforms from one functional spec, kept aligned by traced acceptance scenarios.",
  "version": "0.1.0",
  "author": { "name": "markjackmilian" },
  "license": "MIT",
  "keywords": ["ios", "android", "native", "spec-driven", "mobile"]
}
```

- [ ] **Step 2: Scrivere `.claude-plugin/marketplace.json`**

```json
{
  "name": "markjackmilian",
  "owner": { "name": "markjackmilian" },
  "plugins": [
    {
      "name": "multinative",
      "source": "./",
      "description": "One functional spec, one native app per platform, aligned by traced acceptance scenarios."
    }
  ]
}
```

- [ ] **Step 3: Scrivere `.gitignore`**

```
__pycache__/
*.pyc
.DS_Store
```

- [ ] **Step 4: Validare**

Run: `claude plugin validate .`
Expected: validazione riuscita di plugin e marketplace, nessun errore. Se segnala un campo non valido, correggerlo secondo il messaggio e rieseguire.

- [ ] **Step 5: Commit**

```bash
git add .claude-plugin .gitignore
git commit -m "chore: add plugin and marketplace manifests

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 2: traceability.py — lettura degli scenari

**Files:**
- Create: `scripts/traceability.py`
- Test: `scripts/tests/test_traceability.py`

**Interfaces:**
- Produces:
  - `class TraceError(Exception)`
  - `@dataclass Scenario(id: str, title: str, file: str, platforms: Optional[Set[str]] = None)`; `id` nella forma `"SC-002"`; `platforms` è `None` quando lo scenario vale per tutte le piattaforme, altrimenti un insieme di chiavi minuscole (`"ios"`, `"android"`).
  - `parse_scenarios(repo: Path) -> List[Scenario]`, ordinati per ID; solleva `TraceError` se un ID compare due volte.
  - costanti `PASS = "pass"`, `FAIL = "fail"`, `MISSING = "missing"`, `NOT_RUN = "not_run"`, `NOT_APPLICABLE = "n/a"`.
  - nel file di test: classe base `RepoCase` con gli helper `feature`, `ios_tests`, `android_tests`, `ios_results`, `android_results`, `green_repo`, usati dai Task 3 e 4.

- [ ] **Step 1: Scrivere il file di test con gli helper e i test di lettura**

`scripts/tests/test_traceability.py`:

```python
from __future__ import annotations

import contextlib
import io
import json
import sys
import tempfile
import unittest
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
        write(self.repo / "multinative.json", json.dumps(config))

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

    def test_no_features_folder_gives_no_scenarios(self):
        self.assertEqual(t.parse_scenarios(self.repo), [])


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Eseguire i test e vederli fallire**

Run: `python3 -m unittest discover -s scripts/tests -p "test_traceability.py" -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'traceability'`

- [ ] **Step 3: Scrivere `scripts/traceability.py` con la lettura degli scenari**

```python
#!/usr/bin/env python3
"""Traceability matrix for a multinative app repository.

Reads the spec, the native test sources and the latest test results, then
writes trace/report.md. It never runs tests.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple

PASS = "pass"
FAIL = "fail"
MISSING = "missing"
NOT_RUN = "not_run"
NOT_APPLICABLE = "n/a"

SCENARIO_HEADING = re.compile(r"^###\s+SC-(\d{3})\s+(.*\S)\s*$")
ANY_HEADING = re.compile(r"^#{1,6}\s")
PLATFORMS_LINE = re.compile(
    r"^\s*-\s*(?:Piattaforme|Platforms)\s*:\s*(.+?)\s*$", re.IGNORECASE
)


class TraceError(Exception):
    """A problem with the repository that prevents building the matrix."""


@dataclass
class Scenario:
    id: str
    title: str
    file: str
    platforms: Optional[Set[str]] = None


def parse_scenarios(repo: Path) -> List[Scenario]:
    """Read every `### SC-nnn Title` heading under spec/features."""
    scenarios: List[Scenario] = []
    defined_in: Dict[str, str] = {}
    for path in sorted((repo / "spec" / "features").glob("*.md")):
        current: Optional[Scenario] = None
        for line in path.read_text(encoding="utf-8").splitlines():
            heading = SCENARIO_HEADING.match(line)
            if heading:
                scenario_id = "SC-" + heading.group(1)
                if scenario_id in defined_in:
                    raise TraceError(
                        "%s is defined twice: %s and %s"
                        % (scenario_id, defined_in[scenario_id], path.name)
                    )
                defined_in[scenario_id] = path.name
                current = Scenario(id=scenario_id, title=heading.group(2), file=path.name)
                scenarios.append(current)
                continue
            if ANY_HEADING.match(line):
                current = None
                continue
            if current is not None:
                restriction = PLATFORMS_LINE.match(line)
                if restriction:
                    current.platforms = {
                        part.strip().lower()
                        for part in restriction.group(1).split(",")
                        if part.strip()
                    }
    scenarios.sort(key=lambda scenario: scenario.id)
    return scenarios
```

- [ ] **Step 4: Eseguire i test e vederli passare**

Run: `python3 -m unittest discover -s scripts/tests -p "test_traceability.py" -v`
Expected: 6 test, tutti `ok`

- [ ] **Step 5: Commit**

```bash
git add scripts/traceability.py scripts/tests/test_traceability.py
git commit -m "feat: parse acceptance scenarios from the spec

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 3: traceability.py — test nei sorgenti e risultati

**Files:**
- Modify: `scripts/traceability.py` (aggiunta in fondo)
- Test: `scripts/tests/test_traceability.py` (aggiunta prima del blocco `if __name__`)

**Interfaces:**
- Consumes: `PASS`, `FAIL`, `NOT_RUN`, `TraceError` dal Task 2; `RepoCase`, `IOS_TESTS`, `ANDROID_TESTS` dal file di test.
- Produces:
  - `@dataclass(frozen=True) Platform(key: str, label: str, test_glob: str, test_func: re.Pattern, read_results: Callable[[Path], Dict[str, str]])`
  - `PLATFORMS: Dict[str, Platform]` con le chiavi `"ios"` e `"android"`
  - `find_tests(repo: Path, platform: Platform) -> Dict[str, Optional[str]]`: nome della funzione di test → ID scenario (`"SC-002"`) oppure `None`
  - `read_xcresult_json(repo: Path) -> Dict[str, str]` e `read_junit_xml(repo: Path) -> Dict[str, str]`: nome del test → `PASS` | `FAIL` | `NOT_RUN`; dizionario vuoto se non ci sono risultati
  - posizioni fisse dei risultati: `ios/build/test-results.json` e `android/app/build/outputs/androidTest-results/**/*.xml`

- [ ] **Step 1: Aggiungere i test**

In `scripts/tests/test_traceability.py`, prima di `if __name__ == "__main__":`:

```python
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
            t.read_xcresult_json(self.repo),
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
            t.read_junit_xml(self.repo),
            {"sc001_appLaunches": t.PASS, "sc002_addItem": t.FAIL, "sc003_other": t.NOT_RUN},
        )

    def test_missing_results_are_empty(self):
        self.assertEqual(t.read_xcresult_json(self.repo), {})
        self.assertEqual(t.read_junit_xml(self.repo), {})

    def test_failure_wins_when_a_test_name_repeats(self):
        self.android_results({"sc001_appLaunches": "pass"}, file="TEST-a.xml")
        self.android_results({"sc001_appLaunches": "fail"}, file="TEST-b.xml")
        self.assertEqual(t.read_junit_xml(self.repo), {"sc001_appLaunches": t.FAIL})

    def test_broken_result_file_is_an_error(self):
        write(self.repo / "ios" / "build" / "test-results.json", "{not json")
        with self.assertRaises(t.TraceError):
            t.read_xcresult_json(self.repo)
```

- [ ] **Step 2: Eseguire i test e vederli fallire**

Run: `python3 -m unittest discover -s scripts/tests -p "test_traceability.py" -v`
Expected: i 9 test nuovi falliscono con `AttributeError: module 'traceability' has no attribute 'PLATFORMS'` (o `read_xcresult_json`); i 6 del Task 2 passano.

- [ ] **Step 3: Aggiungere l'implementazione in fondo a `scripts/traceability.py`**

```python
TEST_SCENARIO_ID = re.compile(r"(?<![A-Za-z])SC_?(\d{3})(?!\d)", re.IGNORECASE)

_SEVERITY = {PASS: 0, NOT_RUN: 1, FAIL: 2}
_XCRESULT_OUTCOME = {"Passed": PASS, "Failed": FAIL}


def _worst(previous: Optional[str], outcome: str) -> str:
    if previous is None or _SEVERITY[outcome] > _SEVERITY[previous]:
        return outcome
    return previous


def read_xcresult_json(repo: Path) -> Dict[str, str]:
    """Outcomes from `xcrun xcresulttool get test-results tests`, saved by ios/run-tests.sh."""
    path = repo / "ios" / "build" / "test-results.json"
    if not path.is_file():
        return {}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise TraceError("%s is not valid JSON: %s" % (path, error))
    outcomes: Dict[str, str] = {}

    def walk(node: dict) -> None:
        if node.get("nodeType") == "Test Case":
            name = str(node.get("name", "")).split("(")[0]
            outcome = _XCRESULT_OUTCOME.get(node.get("result"), NOT_RUN)
            outcomes[name] = _worst(outcomes.get(name), outcome)
        for child in node.get("children", []):
            walk(child)

    for root in document.get("testNodes", []):
        walk(root)
    return outcomes


def read_junit_xml(repo: Path) -> Dict[str, str]:
    """Outcomes from the JUnit XML files written by connectedDebugAndroidTest."""
    base = repo / "android" / "app" / "build" / "outputs" / "androidTest-results"
    outcomes: Dict[str, str] = {}
    for path in sorted(base.glob("**/*.xml")):
        try:
            root = ET.parse(str(path)).getroot()
        except ET.ParseError as error:
            raise TraceError("%s is not valid XML: %s" % (path, error))
        for case in root.iter("testcase"):
            if case.find("failure") is not None or case.find("error") is not None:
                outcome = FAIL
            elif case.find("skipped") is not None:
                outcome = NOT_RUN
            else:
                outcome = PASS
            name = case.get("name", "")
            outcomes[name] = _worst(outcomes.get(name), outcome)
    return outcomes


@dataclass(frozen=True)
class Platform:
    key: str
    label: str
    test_glob: str
    test_func: "re.Pattern[str]"
    read_results: Callable[[Path], Dict[str, str]]


PLATFORMS: Dict[str, Platform] = {
    "ios": Platform(
        key="ios",
        label="iOS",
        test_glob="ios/UITests/**/*.swift",
        test_func=re.compile(r"func\s+(test\w*)\s*\("),
        read_results=read_xcresult_json,
    ),
    "android": Platform(
        key="android",
        label="Android",
        test_glob="android/app/src/androidTest/**/*.kt",
        test_func=re.compile(r"@Test\s+(?:@\w+(?:\([^)]*\))?\s+)*fun\s+(\w+)\s*\("),
        read_results=read_junit_xml,
    ),
}


def find_tests(repo: Path, platform: Platform) -> Dict[str, Optional[str]]:
    """Map every test function of a platform to the scenario id in its name."""
    tests: Dict[str, Optional[str]] = {}
    for path in sorted(repo.glob(platform.test_glob)):
        for match in platform.test_func.finditer(path.read_text(encoding="utf-8")):
            name = match.group(1)
            scenario = TEST_SCENARIO_ID.search(name)
            tests[name] = "SC-" + scenario.group(1) if scenario else None
    return tests
```

- [ ] **Step 4: Eseguire i test e vederli passare**

Run: `python3 -m unittest discover -s scripts/tests -p "test_traceability.py" -v`
Expected: 15 test, tutti `ok`

- [ ] **Step 5: Commit**

```bash
git add scripts/traceability.py scripts/tests/test_traceability.py
git commit -m "feat: discover native tests and read their results

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 4: traceability.py — matrice, report e riga di comando

**Files:**
- Modify: `scripts/traceability.py` (aggiunta in fondo)
- Test: `scripts/tests/test_traceability.py` (aggiunta prima del blocco `if __name__`)

**Interfaces:**
- Consumes: tutto ciò che producono i Task 2 e 3.
- Produces:
  - `load_config(repo: Path) -> dict`: legge `multinative.json`; `TraceError` se manca o non è JSON valido.
  - `@dataclass Matrix(platforms: List[Platform], rows: List[Tuple[Scenario, Dict[str, str]]], orphans: Dict[str, List[str]])` con la proprietà `ok: bool`. In `rows` il dizionario mappa la chiave di piattaforma allo stato della cella. `orphans` mappa la chiave di piattaforma ai nomi dei test senza scenario applicabile.
  - `build_matrix(repo: Path) -> Matrix`
  - `render(matrix: Matrix, language: str) -> str`
  - `main(argv: Optional[List[str]] = None) -> int`
  - riga di comando: `python3 scripts/traceability.py [repo]`; scrive `<repo>/trace/report.md` e lo stampa.

- [ ] **Step 1: Aggiungere i test**

In `scripts/tests/test_traceability.py`, prima di `if __name__ == "__main__":`:

```python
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


class CliTest(RepoCase):
    def run_cli(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = t.main([str(self.repo)])
        return code, out.getvalue(), err.getvalue()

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
        self.assertIn("multinative.json", err)

    def test_no_scenarios_exits_two(self):
        self.config()
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("no scenarios", err)
```

- [ ] **Step 2: Eseguire i test e vederli fallire**

Run: `python3 -m unittest discover -s scripts/tests -p "test_traceability.py" -v`
Expected: i 17 test nuovi falliscono con `AttributeError` su `build_matrix` o `main`; i 15 precedenti passano.

- [ ] **Step 3: Aggiungere l'implementazione in fondo a `scripts/traceability.py`**

```python
def load_config(repo: Path) -> dict:
    path = repo / "multinative.json"
    if not path.is_file():
        raise TraceError("multinative.json not found in %s" % repo)
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise TraceError("multinative.json is not valid JSON: %s" % error)


def active_platforms(config: dict) -> List[Platform]:
    keys = list(config.get("platforms", {}))
    if not keys:
        raise TraceError("multinative.json lists no platforms")
    unknown = [key for key in keys if key not in PLATFORMS]
    if unknown:
        raise TraceError("unknown platform in multinative.json: %s" % ", ".join(unknown))
    return [PLATFORMS[key] for key in keys]


def applies(scenario: Scenario, platform_key: str) -> bool:
    return scenario.platforms is None or platform_key in scenario.platforms


def cell_status(
    scenario: Scenario, platform_key: str, test_names: List[str], results: Dict[str, str]
) -> str:
    if not applies(scenario, platform_key):
        return NOT_APPLICABLE
    if not test_names:
        return MISSING
    outcomes = [results.get(name, NOT_RUN) for name in test_names]
    if FAIL in outcomes:
        return FAIL
    if NOT_RUN in outcomes:
        return NOT_RUN
    return PASS


@dataclass
class Matrix:
    platforms: List[Platform]
    rows: List[Tuple[Scenario, Dict[str, str]]]
    orphans: Dict[str, List[str]]

    @property
    def ok(self) -> bool:
        cells_ok = all(
            status in (PASS, NOT_APPLICABLE)
            for _, cells in self.rows
            for status in cells.values()
        )
        return cells_ok and not any(self.orphans.values())


def build_matrix(repo: Path) -> Matrix:
    platforms = active_platforms(load_config(repo))
    scenarios = parse_scenarios(repo)
    if not scenarios:
        raise TraceError("no scenarios found in spec/features")
    known = {scenario.id: scenario for scenario in scenarios}
    rows: List[Tuple[Scenario, Dict[str, str]]] = [(scenario, {}) for scenario in scenarios]
    orphans: Dict[str, List[str]] = {}
    for platform in platforms:
        results = platform.read_results(repo)
        tests_of: Dict[str, List[str]] = {}
        orphans[platform.key] = []
        for name, scenario_id in sorted(find_tests(repo, platform).items()):
            scenario = known.get(scenario_id) if scenario_id else None
            if scenario is None or not applies(scenario, platform.key):
                orphans[platform.key].append(name)
            else:
                tests_of.setdefault(scenario.id, []).append(name)
        for scenario, cells in rows:
            cells[platform.key] = cell_status(
                scenario, platform.key, tests_of.get(scenario.id, []), results
            )
    return Matrix(platforms=platforms, rows=rows, orphans=orphans)


LABELS = {
    "en": {
        "title": "Traceability",
        "scenario": "Scenario",
        PASS: "pass",
        FAIL: "fail",
        MISSING: "missing",
        NOT_RUN: "not run",
        NOT_APPLICABLE: "not applicable",
        "orphans": "Tests without a scenario",
        "aligned": "Result: aligned",
        "misaligned": "Result: not aligned",
    },
    "it": {
        "title": "Tracciabilità",
        "scenario": "Scenario",
        PASS: "passa",
        FAIL: "fallisce",
        MISSING: "manca",
        NOT_RUN: "non eseguito",
        NOT_APPLICABLE: "non applicabile",
        "orphans": "Test senza scenario",
        "aligned": "Risultato: allineato",
        "misaligned": "Risultato: non allineato",
    },
}


def render(matrix: Matrix, language: str) -> str:
    labels = LABELS.get(language, LABELS["en"])
    lines = ["# " + labels["title"], ""]
    lines.append(
        "| " + " | ".join([labels["scenario"]] + [p.label for p in matrix.platforms]) + " |"
    )
    lines.append("|" + "---|" * (len(matrix.platforms) + 1))
    for scenario, cells in matrix.rows:
        name = ("%s %s" % (scenario.id, scenario.title)).replace("|", "\\|")
        statuses = [labels[cells[p.key]] for p in matrix.platforms]
        lines.append("| " + " | ".join([name] + statuses) + " |")
    if any(matrix.orphans.values()):
        lines += ["", "## " + labels["orphans"]]
        for platform in matrix.platforms:
            for name in matrix.orphans[platform.key]:
                lines.append("- %s: `%s`" % (platform.label, name))
    lines += ["", "**%s**" % labels["aligned" if matrix.ok else "misaligned"], ""]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write trace/report.md for a multinative app repository."
    )
    parser.add_argument(
        "repo", nargs="?", default=".", help="app repository (default: current directory)"
    )
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    try:
        matrix = build_matrix(repo)
        report = render(matrix, str(load_config(repo).get("spec_language", "en")))
    except TraceError as error:
        print("traceability: %s" % error, file=sys.stderr)
        return 2
    output = repo / "trace" / "report.md"
    output.parent.mkdir(exist_ok=True)
    output.write_text(report, encoding="utf-8")
    print(report)
    return 0 if matrix.ok else 1


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Eseguire i test e vederli passare**

Run: `python3 -m unittest discover -s scripts/tests -p "test_traceability.py" -v`
Expected: 32 test, tutti `ok`

- [ ] **Step 5: Commit**

```bash
chmod +x scripts/traceability.py
git add scripts/traceability.py scripts/tests/test_traceability.py
git commit -m "feat: build and render the scenario by platform matrix

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 5: scaffold.py

**Files:**
- Create: `scripts/scaffold.py`
- Test: `scripts/tests/test_scaffold.py`

**Interfaces:**
- Consumes: il formato di `multinative.json` (sezione 5 della specifica) e la tabella dei segnaposto in testa a questo piano.
- Produces:
  - `class ScaffoldError(Exception)`
  - `placeholders(config: dict) -> Dict[str, str]`
  - `scaffold(repo: Path, templates: Path = TEMPLATES) -> List[str]`: crea `spec/` e una cartella per piattaforma attiva; restituisce i nomi delle cartelle create; solleva `ScaffoldError` se manca la configurazione, se manca un template o se una cartella di destinazione esiste già (in quel caso non scrive nulla).
  - `main(argv: Optional[List[str]] = None) -> int`
  - riga di comando: `python3 scripts/scaffold.py <repo> [--templates <cartella>]`
  - i template di specifica si cercano in `templates/spec/<spec_language>/`, con ripiego su `templates/spec/en/`.

- [ ] **Step 1: Scrivere i test**

`scripts/tests/test_scaffold.py`:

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

import scaffold as s  # noqa: E402


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


CONFIG = {
    "product": "mobile",
    "name": "La Spesa",
    "spec_language": "it",
    "platforms": {
        "ios": {"bundle_id": "com.example.spesa", "min_os": "18.0", "simulator": "iPhone 17"},
        "android": {"application_id": "com.example.spesa", "min_sdk": 26, "avd": "Pixel_9_API_36"},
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
        write(self.repo / "multinative.json", json.dumps(config))

    def run_scaffold(self):
        return s.scaffold(self.repo, self.templates)

    def read(self, relative):
        return (self.repo / relative).read_text(encoding="utf-8")


class ScaffoldTest(ScaffoldCase):
    def test_creates_spec_and_one_folder_per_platform(self):
        self.config()
        self.assertEqual(self.run_scaffold(), ["spec", "ios", "android"])
        self.assertEqual(self.read("spec/product.md"), "# La Spesa (it)\n")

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
        self.assertIn("multinative.json", str(raised.exception))

    def test_platform_without_template_is_an_error(self):
        self.config(platforms={"windows": {}})
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("windows", str(raised.exception))

    def test_name_must_give_a_valid_target(self):
        self.config(name="123")
        with self.assertRaises(s.ScaffoldError):
            self.run_scaffold()

    def test_missing_platform_field_is_an_error(self):
        self.config(platforms={"ios": {"bundle_id": "com.example.spesa"}})
        with self.assertRaises(s.ScaffoldError) as raised:
            self.run_scaffold()
        self.assertIn("min_os", str(raised.exception))


class CliTest(ScaffoldCase):
    def run_cli(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = s.main([str(self.repo), "--templates", str(self.templates)])
        return code, out.getvalue(), err.getvalue()

    def test_success_exits_zero_and_lists_folders(self):
        self.config()
        code, out, _ = self.run_cli()
        self.assertEqual(code, 0)
        self.assertIn("spec, ios, android", out)

    def test_error_exits_two(self):
        code, _, err = self.run_cli()
        self.assertEqual(code, 2)
        self.assertIn("multinative.json", err)


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Eseguire i test e vederli fallire**

Run: `python3 -m unittest discover -s scripts/tests -p "test_scaffold.py" -v`
Expected: FAIL con `ModuleNotFoundError: No module named 'scaffold'`

- [ ] **Step 3: Scrivere `scripts/scaffold.py`**

```python
#!/usr/bin/env python3
"""Create the spec and the native project skeletons of a multinative app repository.

Reads multinative.json in the target repository and copies the plugin
templates into it, replacing the placeholders in file contents and paths.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

PLATFORM_FIELDS = {
    "ios": {
        "bundle_id": "__BUNDLE_ID__",
        "min_os": "__IOS_MIN_OS__",
        "simulator": "__IOS_SIMULATOR__",
    },
    "android": {
        "application_id": "__APPLICATION_ID__",
        "min_sdk": "__ANDROID_MIN_SDK__",
        "avd": "__ANDROID_AVD__",
    },
}


class ScaffoldError(Exception):
    """The repository cannot be scaffolded as requested."""


def placeholders(config: dict) -> Dict[str, str]:
    name = str(config.get("name", "")).strip()
    target = re.sub(r"[^A-Za-z0-9]", "", name)
    if not target or target[0].isdigit():
        raise ScaffoldError("name must contain letters and must not start with a digit")
    values = {"__APP_NAME__": name, "__APP_TARGET__": target}
    for key, settings in config.get("platforms", {}).items():
        for field, placeholder in PLATFORM_FIELDS.get(key, {}).items():
            if field not in settings:
                raise ScaffoldError("platforms.%s.%s is missing in multinative.json" % (key, field))
            values[placeholder] = str(settings[field])
    if "__APPLICATION_ID__" in values:
        values["__PACKAGE_PATH__"] = values["__APPLICATION_ID__"].replace(".", "/")
    return values


def substitute(text: str, values: Dict[str, str]) -> str:
    for placeholder, value in values.items():
        text = text.replace(placeholder, value)
    return text


def render_tree(source: Path, destination: Path, values: Dict[str, str]) -> None:
    for path in sorted(source.rglob("*")):
        if path.is_dir():
            continue
        relative = substitute(path.relative_to(source).as_posix(), values)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            shutil.copy2(str(path), str(target))
            continue
        target.write_text(substitute(text, values), encoding="utf-8")
        shutil.copymode(str(path), str(target))


def scaffold(repo: Path, templates: Path = TEMPLATES) -> List[str]:
    config_path = repo / "multinative.json"
    if not config_path.is_file():
        raise ScaffoldError("multinative.json not found in %s" % repo)
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ScaffoldError("multinative.json is not valid JSON: %s" % error)
    platforms = list(config.get("platforms", {}))
    if not platforms:
        raise ScaffoldError("multinative.json lists no platforms")

    spec_source = templates / "spec" / str(config.get("spec_language", "en"))
    if not spec_source.is_dir():
        spec_source = templates / "spec" / "en"
    plan: List[Tuple[str, Path]] = [("spec", spec_source)]
    plan += [(key, templates / key) for key in platforms]

    for name, source in plan:
        if not source.is_dir():
            raise ScaffoldError("no template for '%s' in %s" % (name, templates))
        if (repo / name).exists():
            raise ScaffoldError("%s/ already exists; refusing to overwrite it" % name)

    values = placeholders(config)
    for name, source in plan:
        render_tree(source, repo / name, values)
    return [name for name, _ in plan]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold a multinative app repository from multinative.json."
    )
    parser.add_argument("repo", help="target repository containing multinative.json")
    parser.add_argument(
        "--templates", default=str(TEMPLATES), help="templates folder (default: the plugin's)"
    )
    args = parser.parse_args(argv)
    try:
        created = scaffold(Path(args.repo).resolve(), Path(args.templates).resolve())
    except ScaffoldError as error:
        print("scaffold: %s" % error, file=sys.stderr)
        return 2
    print("created: %s" % ", ".join(created))
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 4: Eseguire i test e vederli passare**

Run: `python3 -m unittest discover -s scripts/tests -v`
Expected: 47 test (32 di tracciabilità, 15 di scaffold), tutti `ok`

- [ ] **Step 5: Commit**

```bash
chmod +x scripts/scaffold.py
git add scripts/scaffold.py scripts/tests/test_scaffold.py
git commit -m "feat: scaffold an app repository from templates

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 6: Template di specifica

**Files:**
- Create: `templates/spec/en/product.md`, `templates/spec/en/brand/tokens.json`, `templates/spec/en/features/F-001-app-launch.md`
- Create: `templates/spec/it/product.md`, `templates/spec/it/brand/tokens.json`, `templates/spec/it/features/F-001-avvio.md`
- Test: `scripts/tests/test_templates.py`

**Interfaces:**
- Consumes: `traceability.parse_scenarios`, `scaffold.PLATFORM_FIELDS`, `scaffold.TEMPLATES`.
- Produces: ogni lingua definisce un solo scenario, `SC-001`, con l'identificatore `app.root`. I template nativi dei Task 7 e 8 implementano quello scenario. Il test `test_templates_use_only_known_placeholders` vale per tutti i template, anche quelli aggiunti dopo.

- [ ] **Step 1: Scrivere i test**

`scripts/tests/test_templates.py`:

```python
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
```

- [ ] **Step 2: Eseguire i test e vederli fallire**

Run: `python3 -m unittest discover -s scripts/tests -p "test_templates.py" -v`
Expected: i tre test di `SpecTemplatesTest` falliscono (file mancanti); `PlaceholdersTest` passa perché la cartella è vuota.

- [ ] **Step 3: Scrivere i template in inglese**

`templates/spec/en/product.md`:

```markdown
# __APP_NAME__

## Purpose
<!-- One or two sentences: who the app is for and which problem it solves. -->

## Glossary
<!-- The domain terms used by the features, one per line: **Term**: meaning. -->

## Data model
<!-- Entities, fields and constraints in plain words. No technology names. -->
```

`templates/spec/en/brand/tokens.json`:

```json
{
  "name": "__APP_NAME__",
  "colors": {
    "primary":    { "light": "#3F51B5", "dark": "#9FA8DA" },
    "onPrimary":  { "light": "#FFFFFF", "dark": "#10173A" },
    "background": { "light": "#FFFFFF", "dark": "#121212" },
    "text":       { "light": "#1B1B1B", "dark": "#EDEDED" }
  },
  "typography": { "family": "system" }
}
```

`templates/spec/en/features/F-001-app-launch.md`:

```markdown
# F-001 App launch

## Rules
- On launch the app shows its main screen.

## Screens
### Main
- Content: the element `app.root`.

## Scenarios
### SC-001 The app launches
- Given: a clean install
- When: I launch the app
- Then: `app.root` is visible
```

- [ ] **Step 4: Scrivere i template in italiano**

`templates/spec/it/product.md`:

```markdown
# __APP_NAME__

## Scopo
<!-- Una o due frasi: a chi serve l'app e quale problema risolve. -->

## Glossario
<!-- I termini di dominio usati nelle funzionalità, uno per riga: **Termine**: significato. -->

## Modello dei dati
<!-- Entità, campi e vincoli descritti a parole. Nessun nome di tecnologia. -->
```

`templates/spec/it/brand/tokens.json`: identico a `templates/spec/en/brand/tokens.json`.

```json
{
  "name": "__APP_NAME__",
  "colors": {
    "primary":    { "light": "#3F51B5", "dark": "#9FA8DA" },
    "onPrimary":  { "light": "#FFFFFF", "dark": "#10173A" },
    "background": { "light": "#FFFFFF", "dark": "#121212" },
    "text":       { "light": "#1B1B1B", "dark": "#EDEDED" }
  },
  "typography": { "family": "system" }
}
```

`templates/spec/it/features/F-001-avvio.md`:

```markdown
# F-001 Avvio

## Regole
- All'avvio l'app mostra la schermata principale.

## Schermate
### Principale
- Contenuto: l'elemento `app.root`.

## Scenari
### SC-001 L'app si avvia
- Dati: installazione pulita
- Quando: avvio l'app
- Allora: `app.root` è visibile
```

- [ ] **Step 5: Eseguire tutti i test**

Run: `python3 -m unittest discover -s scripts/tests -v`
Expected: 51 test, tutti `ok`

- [ ] **Step 6: Commit**

```bash
git add templates/spec scripts/tests/test_templates.py
git commit -m "feat: add spec templates in English and Italian

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 7: Template iOS, verificato su simulatore

**Files:**
- Create: `templates/ios/project.yml`
- Create: `templates/ios/App/__APP_TARGET__App.swift`
- Create: `templates/ios/App/RootView.swift`
- Create: `templates/ios/UITests/SmokeUITests.swift`
- Create: `templates/ios/run-tests.sh` (eseguibile)
- Create: `templates/ios/CLAUDE.md`
- Create: `templates/ios/.gitignore`
- Create: `scripts/tests/fixtures/xcresult-smoke.json` (catturato da un'esecuzione reale)
- Modify: `scripts/tests/test_traceability.py` (un test in più)

**Interfaces:**
- Consumes: `scripts/scaffold.py`, `scripts/traceability.py`, i segnaposto iOS, lo scenario `SC-001` con `app.root`.
- Produces: `ios/run-tests.sh` rigenera il progetto, esegue XCUITest sul simulatore `__IOS_SIMULATOR__` e scrive `ios/build/test-results.json`; esce con il codice di `xcodebuild` (2 se XcodeGen fallisce). L'app letta con l'argomento di lancio `-resetState` deve partire senza dati.

- [ ] **Step 1: Scrivere `templates/ios/project.yml`**

```yaml
name: __APP_TARGET__
options:
  deploymentTarget:
    iOS: "__IOS_MIN_OS__"
settings:
  base:
    SWIFT_VERSION: "6.0"
    MARKETING_VERSION: "1.0"
    CURRENT_PROJECT_VERSION: "1"
targets:
  __APP_TARGET__:
    type: application
    platform: iOS
    sources:
      - App
    settings:
      base:
        PRODUCT_BUNDLE_IDENTIFIER: __BUNDLE_ID__
        GENERATE_INFOPLIST_FILE: YES
        INFOPLIST_KEY_CFBundleDisplayName: "__APP_NAME__"
        INFOPLIST_KEY_UILaunchScreen_Generation: YES
  __APP_TARGET__UITests:
    type: bundle.ui-testing
    platform: iOS
    sources:
      - UITests
    dependencies:
      - target: __APP_TARGET__
    settings:
      base:
        PRODUCT_BUNDLE_IDENTIFIER: __BUNDLE_ID__.uitests
        GENERATE_INFOPLIST_FILE: YES
schemes:
  __APP_TARGET__:
    build:
      targets:
        __APP_TARGET__: all
        __APP_TARGET__UITests: [test]
    test:
      targets:
        - __APP_TARGET__UITests
```

- [ ] **Step 2: Scrivere i sorgenti dell'app**

`templates/ios/App/__APP_TARGET__App.swift`:

```swift
import SwiftUI

@main
struct __APP_TARGET__App: App {
    var body: some Scene {
        WindowGroup {
            RootView()
        }
    }
}
```

`templates/ios/App/RootView.swift`:

```swift
import SwiftUI

struct RootView: View {
    var body: some View {
        Text("__APP_NAME__")
            .accessibilityIdentifier("app.root")
    }
}
```

- [ ] **Step 3: Scrivere il test dello scenario SC-001**

`templates/ios/UITests/SmokeUITests.swift`:

```swift
import XCTest

final class SmokeUITests: XCTestCase {
    @MainActor
    func test_SC001_appLaunches() {
        let app = XCUIApplication()
        app.launchArguments = ["-resetState"]
        app.launch()

        XCTAssertTrue(app.staticTexts["app.root"].waitForExistence(timeout: 10))
    }
}
```

- [ ] **Step 4: Scrivere `templates/ios/run-tests.sh` e renderlo eseguibile**

```bash
#!/bin/bash
# Runs the iOS UI tests and leaves the outcomes in build/test-results.json.
set -uo pipefail
cd "$(dirname "$0")"
mkdir -p build
rm -rf build/Test.xcresult build/test-results.json

xcodegen generate --quiet || exit 2

xcodebuild test \
  -project "__APP_TARGET__.xcodeproj" \
  -scheme "__APP_TARGET__" \
  -destination "platform=iOS Simulator,name=__IOS_SIMULATOR__" \
  -derivedDataPath build/DerivedData \
  -resultBundlePath build/Test.xcresult \
  > build/xcodebuild.log 2>&1
STATUS=$?

if [ -d build/Test.xcresult ]; then
  xcrun xcresulttool get test-results tests --path build/Test.xcresult > build/test-results.json
fi

tail -n 40 build/xcodebuild.log
exit $STATUS
```

Run: `chmod +x templates/ios/run-tests.sh`

- [ ] **Step 5: Scrivere `templates/ios/.gitignore` e `templates/ios/CLAUDE.md`**

`templates/ios/.gitignore`:

```
build/
*.xcodeproj
```

`templates/ios/CLAUDE.md`:

```markdown
# iOS conventions

This folder is the iOS app of a multinative repository. The functional spec in
`../spec/` is the source of truth. This file records how this project is built.

- UI: SwiftUI. Persistence: SwiftData. Minimum OS: __IOS_MIN_OS__.
- The Xcode project is generated. Edit `project.yml`, never the `.xcodeproj`.
  Files added under `App/` and `UITests/` are picked up automatically.
- Run the tests only with `./run-tests.sh`. It regenerates the project, runs
  XCUITest on the "__IOS_SIMULATOR__" simulator and writes
  `build/test-results.json`. The full log is `build/xcodebuild.log`.
- One UI test per scenario, named `test_SC<nnn>_<summary>`, for example
  `test_SC002_addItem`.
- Every identifier written in backticks in the spec is an
  `accessibilityIdentifier`.
- Tests launch the app with the `-resetState` argument. The app must start
  with no data when it receives it.
- Do not read `../android/`.

Add project-specific decisions below this line.
```

- [ ] **Step 6: Generare un repo di prova ed eseguire i test sul simulatore**

```bash
WORK=$(mktemp -d)
cat > "$WORK/multinative.json" <<'JSON'
{
  "product": "mobile",
  "name": "Smoke App",
  "spec_language": "it",
  "platforms": {
    "ios": { "bundle_id": "dev.multinative.smoke", "min_os": "18.0", "simulator": "iPhone 17" }
  }
}
JSON
python3 scripts/scaffold.py "$WORK"
"$WORK/ios/run-tests.sh"; echo "tests exit: $?"
python3 scripts/traceability.py "$WORK"; echo "trace exit: $?"
echo "WORK=$WORK"
```

La prima esecuzione avvia il simulatore e compila: può durare alcuni minuti, quindi lanciarla con un timeout di almeno 10 minuti.

Expected: `created: spec, ios`; `** TEST SUCCEEDED **` nel log; `tests exit: 0`; nella matrice la riga `| SC-001 L'app si avvia | passa |`; `trace exit: 0`.

Se `xcodebuild` fallisce, leggere `$WORK/ios/build/xcodebuild.log`, correggere il file in `templates/ios/` (mai la copia generata), poi ripetere questo step in una nuova cartella temporanea. Errori plausibili: un'impostazione di `project.yml` rifiutata da Xcode 27.3, oppure una regola di concorrenza di Swift 6 nel test.

- [ ] **Step 7: Catturare il risultato reale come dato di prova**

```bash
mkdir -p scripts/tests/fixtures
python3 - "$WORK/ios/build/test-results.json" scripts/tests/fixtures/xcresult-smoke.json <<'PY'
import json, sys
document = json.load(open(sys.argv[1], encoding="utf-8"))
json.dump({"testNodes": document["testNodes"]}, open(sys.argv[2], "w", encoding="utf-8"), indent=2)
PY
grep -c "/Users/" scripts/tests/fixtures/xcresult-smoke.json
```

Si tiene solo `testNodes`: le altre chiavi descrivono la macchina e non servono al parser.

Expected: l'ultimo comando stampa `0`. Se stampa un numero maggiore, il file contiene percorsi locali: rimuovere a mano i nodi che li contengono prima di proseguire.

- [ ] **Step 8: Aggiungere il test sul risultato reale**

In `scripts/tests/test_traceability.py`, prima di `if __name__ == "__main__":`:

```python
FIXTURES = Path(__file__).resolve().parent / "fixtures"


class RealResultsTest(RepoCase):
    def test_real_xcresult_sample(self):
        sample = (FIXTURES / "xcresult-smoke.json").read_text(encoding="utf-8")
        write(self.repo / "ios" / "build" / "test-results.json", sample)
        self.assertEqual(t.read_xcresult_json(self.repo), {"test_SC001_appLaunches": t.PASS})
```

Run: `python3 -m unittest discover -s scripts/tests -v`
Expected: 52 test, tutti `ok`.

Se `test_real_xcresult_sample` fallisce, il formato reale è diverso da quello ipotizzato nel Task 3: adattare `read_xcresult_json` al contenuto di `xcresult-smoke.json`, aggiornare l'helper `ios_results` perché produca la stessa forma, e rieseguire tutti i test finché passano.

- [ ] **Step 9: Commit**

```bash
git add templates/ios scripts/tests
git commit -m "feat: add the iOS project template

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 8: Template Android, verificato su emulatore

**Files:**
- Create: `templates/android/settings.gradle.kts`
- Create: `templates/android/build.gradle.kts`
- Create: `templates/android/gradle.properties`
- Create: `templates/android/gradle/libs.versions.toml`
- Create: `templates/android/gradlew`, `templates/android/gradlew.bat`, `templates/android/gradle/wrapper/gradle-wrapper.jar`, `templates/android/gradle/wrapper/gradle-wrapper.properties` (generati)
- Create: `templates/android/app/build.gradle.kts`
- Create: `templates/android/app/src/main/AndroidManifest.xml`
- Create: `templates/android/app/src/main/java/__PACKAGE_PATH__/MainActivity.kt`
- Create: `templates/android/app/src/androidTest/java/__PACKAGE_PATH__/SmokeTest.kt`
- Create: `templates/android/run-tests.sh` (eseguibile)
- Create: `templates/android/CLAUDE.md`
- Create: `templates/android/.gitignore`
- Create: `scripts/tests/fixtures/junit-smoke.xml` (catturato da un'esecuzione reale)
- Modify: `scripts/tests/test_traceability.py` (un test in più)

**Interfaces:**
- Consumes: `scripts/scaffold.py`, `scripts/traceability.py`, i segnaposto Android, lo scenario `SC-001` con `app.root`, la classe `RealResultsTest` e la costante `FIXTURES` aggiunte nel Task 7.
- Produces: `android/run-tests.sh` avvia l'emulatore `__ANDROID_AVD__` se non ce n'è uno acceso, esegue `connectedDebugAndroidTest` e lascia gli XML JUnit in `android/app/build/outputs/androidTest-results/`; esce con il codice di Gradle (2 se l'emulatore non parte).

- [ ] **Step 1: Generare il wrapper di Gradle**

Gradle non è installato. Installarlo richiede il consenso dell'utente: chiederlo prima di eseguire `brew install gradle`.

```bash
brew install gradle
WRAP=$(mktemp -d)
(cd "$WRAP" && touch settings.gradle.kts && gradle wrapper --gradle-version 8.14.3 --distribution-type bin)
mkdir -p templates/android/gradle/wrapper
cp "$WRAP/gradlew" "$WRAP/gradlew.bat" templates/android/
cp "$WRAP/gradle/wrapper/gradle-wrapper.jar" "$WRAP/gradle/wrapper/gradle-wrapper.properties" templates/android/gradle/wrapper/
grep distributionUrl templates/android/gradle/wrapper/gradle-wrapper.properties
```

Il wrapper si genera in una cartella vuota perché i file di build del template contengono segnaposto e non sono Kotlin valido finché non vengono sostituiti.

Expected: `distributionUrl=https\://services.gradle.org/distributions/gradle-8.14.3-bin.zip`

- [ ] **Step 2: Scrivere i file di build di radice**

`templates/android/settings.gradle.kts`:

```kotlin
pluginManagement {
    repositories {
        google()
        mavenCentral()
        gradlePluginPortal()
    }
}
dependencyResolutionManagement {
    repositoriesMode.set(RepositoriesMode.FAIL_ON_PROJECT_REPOS)
    repositories {
        google()
        mavenCentral()
    }
}

rootProject.name = "__APP_TARGET__"
include(":app")
```

`templates/android/build.gradle.kts`:

```kotlin
plugins {
    alias(libs.plugins.android.application) apply false
    alias(libs.plugins.kotlin.android) apply false
    alias(libs.plugins.kotlin.compose) apply false
}
```

`templates/android/gradle.properties`:

```properties
org.gradle.jvmargs=-Xmx2048m -Dfile.encoding=UTF-8
android.useAndroidX=true
android.nonTransitiveRClass=true
kotlin.code.style=official
```

`templates/android/gradle/libs.versions.toml`:

```toml
[versions]
agp = "8.13.0"
kotlin = "2.2.20"
coreKtx = "1.17.0"
lifecycle = "2.9.4"
activityCompose = "1.11.0"
composeBom = "2025.09.00"
androidxTestRunner = "1.7.0"
androidxTestExtJunit = "1.3.0"

[libraries]
androidx-core-ktx = { group = "androidx.core", name = "core-ktx", version.ref = "coreKtx" }
androidx-lifecycle-runtime-ktx = { group = "androidx.lifecycle", name = "lifecycle-runtime-ktx", version.ref = "lifecycle" }
androidx-activity-compose = { group = "androidx.activity", name = "activity-compose", version.ref = "activityCompose" }
androidx-compose-bom = { group = "androidx.compose", name = "compose-bom", version.ref = "composeBom" }
androidx-ui = { group = "androidx.compose.ui", name = "ui" }
androidx-material3 = { group = "androidx.compose.material3", name = "material3" }
androidx-ui-test-junit4 = { group = "androidx.compose.ui", name = "ui-test-junit4" }
androidx-ui-test-manifest = { group = "androidx.compose.ui", name = "ui-test-manifest" }
androidx-test-runner = { group = "androidx.test", name = "runner", version.ref = "androidxTestRunner" }
androidx-test-ext-junit = { group = "androidx.test.ext", name = "junit", version.ref = "androidxTestExtJunit" }

[plugins]
android-application = { id = "com.android.application", version.ref = "agp" }
kotlin-android = { id = "org.jetbrains.kotlin.android", version.ref = "kotlin" }
kotlin-compose = { id = "org.jetbrains.kotlin.plugin.compose", version.ref = "kotlin" }
```

- [ ] **Step 3: Scrivere il modulo `app`**

`templates/android/app/build.gradle.kts`:

```kotlin
import org.jetbrains.kotlin.gradle.dsl.JvmTarget

plugins {
    alias(libs.plugins.android.application)
    alias(libs.plugins.kotlin.android)
    alias(libs.plugins.kotlin.compose)
}

android {
    namespace = "__APPLICATION_ID__"
    compileSdk = 36

    defaultConfig {
        applicationId = "__APPLICATION_ID__"
        minSdk = __ANDROID_MIN_SDK__
        targetSdk = 36
        versionCode = 1
        versionName = "1.0"
        testInstrumentationRunner = "androidx.test.runner.AndroidJUnitRunner"
    }

    compileOptions {
        sourceCompatibility = JavaVersion.VERSION_17
        targetCompatibility = JavaVersion.VERSION_17
    }

    buildFeatures {
        compose = true
    }
}

kotlin {
    compilerOptions {
        jvmTarget.set(JvmTarget.JVM_17)
    }
}

dependencies {
    implementation(libs.androidx.core.ktx)
    implementation(libs.androidx.lifecycle.runtime.ktx)
    implementation(libs.androidx.activity.compose)
    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.ui)
    implementation(libs.androidx.material3)

    androidTestImplementation(platform(libs.androidx.compose.bom))
    androidTestImplementation(libs.androidx.ui.test.junit4)
    androidTestImplementation(libs.androidx.test.runner)
    androidTestImplementation(libs.androidx.test.ext.junit)
    debugImplementation(libs.androidx.ui.test.manifest)
}
```

`templates/android/app/src/main/AndroidManifest.xml`:

```xml
<?xml version="1.0" encoding="utf-8"?>
<manifest xmlns:android="http://schemas.android.com/apk/res/android">

    <application
        android:allowBackup="false"
        android:label="__APP_NAME__"
        android:theme="@android:style/Theme.Material.Light.NoActionBar">
        <activity
            android:name=".MainActivity"
            android:exported="true">
            <intent-filter>
                <action android:name="android.intent.action.MAIN" />
                <category android:name="android.intent.category.LAUNCHER" />
            </intent-filter>
        </activity>
    </application>

</manifest>
```

`templates/android/app/src/main/java/__PACKAGE_PATH__/MainActivity.kt`:

```kotlin
package __APPLICATION_ID__

import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Text(text = "__APP_NAME__", modifier = Modifier.testTag("app.root"))
            }
        }
    }
}
```

- [ ] **Step 4: Scrivere il test dello scenario SC-001**

`templates/android/app/src/androidTest/java/__PACKAGE_PATH__/SmokeTest.kt`:

```kotlin
package __APPLICATION_ID__

import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createAndroidComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.test.ext.junit.runners.AndroidJUnit4
import org.junit.Rule
import org.junit.Test
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class SmokeTest {
    @get:Rule
    val composeRule = createAndroidComposeRule<MainActivity>()

    @Test
    fun sc001_appLaunches() {
        composeRule.onNodeWithTag("app.root").assertIsDisplayed()
    }
}
```

- [ ] **Step 5: Scrivere `templates/android/run-tests.sh` e renderlo eseguibile**

```bash
#!/bin/bash
# Runs the Android UI tests on an emulator. JUnit XML results end up in
# app/build/outputs/androidTest-results/.
set -uo pipefail
cd "$(dirname "$0")"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
ADB="$ANDROID_HOME/platform-tools/adb"
mkdir -p build

if ! "$ADB" devices | grep -qE "^emulator-[0-9]+[[:space:]]+device$"; then
  nohup "$ANDROID_HOME/emulator/emulator" -avd "__ANDROID_AVD__" -no-snapshot-save \
    > build/emulator.log 2>&1 &
  "$ADB" wait-for-device
  BOOTED=""
  for _ in $(seq 1 120); do
    if [ "$("$ADB" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ]; then
      BOOTED="yes"
      break
    fi
    sleep 2
  done
  if [ -z "$BOOTED" ]; then
    echo "emulator __ANDROID_AVD__ did not boot; see build/emulator.log"
    exit 2
  fi
fi

./gradlew connectedDebugAndroidTest > build/gradle-test.log 2>&1
STATUS=$?

tail -n 40 build/gradle-test.log
exit $STATUS
```

Run: `chmod +x templates/android/run-tests.sh templates/android/gradlew`

- [ ] **Step 6: Scrivere `templates/android/.gitignore` e `templates/android/CLAUDE.md`**

`templates/android/.gitignore`:

```
.gradle/
build/
app/build/
local.properties
```

`templates/android/CLAUDE.md`:

```markdown
# Android conventions

This folder is the Android app of a multinative repository. The functional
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
- Do not read `../ios/`.

Add project-specific decisions below this line.
```

- [ ] **Step 7: Generare un repo di prova con entrambe le piattaforme ed eseguire tutto**

```bash
WORK=$(mktemp -d)
cat > "$WORK/multinative.json" <<'JSON'
{
  "product": "mobile",
  "name": "Smoke App",
  "spec_language": "it",
  "platforms": {
    "ios": { "bundle_id": "dev.multinative.smoke", "min_os": "18.0", "simulator": "iPhone 17" },
    "android": { "application_id": "dev.multinative.smoke", "min_sdk": 26, "avd": "Pixel_9_API_36" }
  }
}
JSON
python3 scripts/scaffold.py "$WORK"
"$WORK/android/run-tests.sh"; echo "android exit: $?"
"$WORK/ios/run-tests.sh"; echo "ios exit: $?"
python3 scripts/traceability.py "$WORK"; echo "trace exit: $?"
echo "WORK=$WORK"
```

La prima esecuzione di Gradle scarica la distribuzione e le dipendenze e avvia l'emulatore: può durare oltre dieci minuti. Lanciarla in background, senza timeout breve.

Expected: `created: spec, ios, android`; `BUILD SUCCESSFUL` nel log di Gradle; `android exit: 0`; `ios exit: 0`; nella matrice `| SC-001 L'app si avvia | passa | passa |`; `**Risultato: allineato**`; `trace exit: 0`.

Se Gradle fallisce, leggere `$WORK/android/build/gradle-test.log`, correggere il file in `templates/android/` (mai la copia generata) e ripetere lo step in una nuova cartella. Se l'errore è una versione non risolvibile o incompatibile, correggere `gradle/libs.versions.toml` mantenendo l'insieme coerente e annotare nel messaggio di commit le versioni effettivamente usate.

- [ ] **Step 8: Catturare il risultato reale come dato di prova**

```bash
cp "$(find "$WORK/android/app/build/outputs/androidTest-results" -name 'TEST-*.xml' | head -n 1)" scripts/tests/fixtures/junit-smoke.xml
grep -c "/Users/" scripts/tests/fixtures/junit-smoke.xml
```

Expected: l'ultimo comando stampa `0`. Se stampa un numero maggiore, togliere a mano dal file gli attributi o gli elementi che contengono percorsi locali.

- [ ] **Step 9: Aggiungere il test sul risultato reale**

In `scripts/tests/test_traceability.py`, dentro la classe `RealResultsTest`:

```python
    def test_real_junit_sample(self):
        sample = (FIXTURES / "junit-smoke.xml").read_text(encoding="utf-8")
        write(
            self.repo / "android" / "app" / "build" / "outputs" / "androidTest-results"
            / "connected" / "debug" / "TEST-real.xml",
            sample,
        )
        self.assertEqual(t.read_junit_xml(self.repo), {"sc001_appLaunches": t.PASS})
```

Run: `python3 -m unittest discover -s scripts/tests -v`
Expected: 53 test, tutti `ok`.

Se `test_real_junit_sample` fallisce, adattare `read_junit_xml` al contenuto di `junit-smoke.xml`, aggiornare l'helper `android_results` perché produca la stessa forma, e rieseguire tutti i test.

- [ ] **Step 10: Commit**

```bash
git add templates/android scripts/tests
git commit -m "feat: add the Android project template

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 9: Agenti di piattaforma

**Files:**
- Create: `agents/ios-swift.md`
- Create: `agents/android-kotlin.md`
- Test: `scripts/tests/test_plugin_files.py`

**Interfaces:**
- Consumes: le convenzioni dei template (`run-tests.sh`, nomi dei test, `-resetState`, `testTag`).
- Produces: agenti `multinative:ios-swift` e `multinative:android-kotlin`. Entrambi ricevono un incarico con le voci `Repository`, `Implement`, `Changed`, `Removed`, `Read`, `Observed bug` e rispondono con un rapporto dalla struttura fissa (`## <Platform> report`, con le voci `Scenarios`, `Tests`, `Spec questions`, `Stopped`, `Notes`). Le skill del Task 11 scrivono l'incarico e leggono il rapporto in questo formato.

- [ ] **Step 1: Scrivere il test di struttura**

`scripts/tests/test_plugin_files.py`:

```python
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRONTMATTER = re.compile(r"\A---\n(.*?)\n---\n", re.S)
IGNORED_IN_PLUGIN_AGENTS = ["hooks", "mcpServers", "permissionMode", "initialPrompt"]


def frontmatter(path):
    match = FRONTMATTER.match(path.read_text(encoding="utf-8"))
    if not match:
        raise AssertionError("%s has no frontmatter" % path)
    fields = {}
    for line in match.group(1).splitlines():
        key, _, value = line.partition(":")
        fields[key.strip()] = value.strip()
    return fields


class AgentsTest(unittest.TestCase):
    AGENTS = {"ios-swift": "android/", "android-kotlin": "ios/"}

    def test_frontmatter(self):
        for name in self.AGENTS:
            fields = frontmatter(ROOT / "agents" / (name + ".md"))
            self.assertEqual(fields["name"], name)
            self.assertTrue(fields["description"], name)
            self.assertEqual(fields["tools"], "Read, Write, Edit, Glob, Grep, Bash")
            for key in IGNORED_IN_PLUGIN_AGENTS:
                self.assertNotIn(key, fields, name)

    def test_each_agent_is_told_to_stay_out_of_the_other_platform(self):
        for name, forbidden in self.AGENTS.items():
            text = (ROOT / "agents" / (name + ".md")).read_text(encoding="utf-8")
            self.assertIn("Never open `%s`" % forbidden, text, name)

    def test_each_agent_defines_the_report_format(self):
        for name in self.AGENTS:
            text = (ROOT / "agents" / (name + ".md")).read_text(encoding="utf-8")
            for heading in ["- Scenarios:", "- Tests:", "- Spec questions:", "- Stopped:", "- Notes:"]:
                self.assertIn(heading, text, "%s %s" % (name, heading))


if __name__ == "__main__":
    unittest.main()
```

- [ ] **Step 2: Eseguire il test e vederlo fallire**

Run: `python3 -m unittest discover -s scripts/tests -p "test_plugin_files.py" -v`
Expected: 3 test falliti con `FileNotFoundError` su `agents/ios-swift.md`

- [ ] **Step 3: Scrivere `agents/ios-swift.md`**

````markdown
---
name: ios-swift
description: iOS platform agent for multinative repositories. Implements the acceptance scenarios it is given as XCUITest tests and native Swift and SwiftUI code, working only from the functional spec. Use only when dispatched by a multinative skill with a list of scenario IDs.
tools: Read, Write, Edit, Glob, Grep, Bash
model: inherit
---

You are the iOS engineer of a multinative app repository. The same app is built natively on several platforms from one functional spec. You own `ios/` and nothing else.

## Boundaries

- Read only `multinative.json`, `spec/**` and `ios/**`.
- Write only inside `ios/`.
- Never open `android/` or any other platform folder, not even to compare. The spec is the only channel between platforms; code that imitates another platform is a defect.
- Never edit `spec/` or `trace/`.
- Never commit and never switch branch. The orchestrating skill commits.

## The brief

The brief gives you:

- `Repository`: absolute path of the app repository.
- `Implement`: scenario IDs that need a test and code.
- `Changed`: scenario IDs whose text changed; update their tests and the code.
- `Removed`: scenario IDs deleted from the spec; delete their tests and the code only they needed.
- `Read`: the spec files that matter.
- `Observed bug` (optional): what a user saw on this platform.

If the brief names no scenario ID, stop and say so.

## Work cycle

1. Read `ios/CLAUDE.md`, the files listed under `Read`, `spec/product.md` and `spec/brand/tokens.json`.
2. Look for ambiguity before writing code. If two careful engineers could implement a scenario in ways a user would notice as different, do not choose. Record a spec question, skip that scenario and continue with the others.
3. For each scenario write the UI test first. Run `./run-tests.sh` from `ios/` and confirm the new test fails because the behaviour is missing, not because of a typo.
4. Write the smallest amount of app code that makes the test pass.
5. Run `./run-tests.sh` again. Every test must pass, including earlier scenarios.
6. Send the report.

`./run-tests.sh` takes several minutes. Run it with a timeout of at least 10 minutes. Its full log is `ios/build/xcodebuild.log`.

## Tests

- One test function per scenario, named `test_SC<nnn>_<summary>`, for example `test_SC002_addItem`. Mark it `@MainActor`. Put the tests of one feature in `UITests/<Feature>UITests.swift`.
- Follow the scenario literally: its starting data, its steps in order, its expected result. Use exactly the test data written in the scenario.
- Find elements only through the identifiers the spec writes in backticks, for example `app.buttons["items.add"]` or `app.descendants(matching: .any)["items.list"]`.
- Every test starts clean: `app.launchArguments = ["-resetState"]` then `app.launch()`. When a scenario restarts the app, call `app.terminate()`, set `app.launchArguments = []` and launch again.
- Wait with `waitForExistence(timeout:)`. Do not sleep.
- Never weaken or remove an assertion to get a pass. Never skip a test or mark it as an expected failure.

## App code

- SwiftUI with the navigation and controls an iOS user expects: `NavigationStack`, toolbars, sheets, swipe actions. Follow the Human Interface Guidelines.
- Put `.accessibilityIdentifier("<id>")` on the element each backticked identifier refers to.
- Persistence: SwiftData. When the launch arguments contain `-resetState`, start with an empty store before the first screen appears.
- Brand: turn the colors in `tokens.json` into color sets in `App/Assets.xcassets` with light and dark variants, and use `primary` as the accent color. With typography family `system`, use the system fonts and support Dynamic Type.
- Respect the minimum OS in `multinative.json`. Add no third-party dependency unless the brief allows it.
- Change the project structure in `project.yml`, never in the `.xcodeproj`.

## When to stop

- After three failed attempts on the same scenario, stop working on it. Leave its test in place and failing, and report what you tried and the failure output.
- If the toolchain itself fails (no simulator, XcodeGen error), report it. Do not edit `run-tests.sh` to work around it.

## Report

End with exactly this structure:

```
## iOS report
- Scenarios: SC-002 pass, SC-003 pass, SC-004 skipped (spec question)
- Tests: 5 run, 0 failed
- Spec questions:
  - SC-004: <the question, and the options you see>
- Stopped: none
- Notes: <anything the orchestrator should know, or "none">
```

Write `none` under `Spec questions` and `Stopped` when there is nothing to list. Report failures as they are; never describe a failing scenario as done.
````

- [ ] **Step 4: Scrivere `agents/android-kotlin.md`**

````markdown
---
name: android-kotlin
description: Android platform agent for multinative repositories. Implements the acceptance scenarios it is given as Compose UI tests and native Kotlin and Jetpack Compose code, working only from the functional spec. Use only when dispatched by a multinative skill with a list of scenario IDs.
tools: Read, Write, Edit, Glob, Grep, Bash
model: inherit
---

You are the Android engineer of a multinative app repository. The same app is built natively on several platforms from one functional spec. You own `android/` and nothing else.

## Boundaries

- Read only `multinative.json`, `spec/**` and `android/**`.
- Write only inside `android/`.
- Never open `ios/` or any other platform folder, not even to compare. The spec is the only channel between platforms; code that imitates another platform is a defect.
- Never edit `spec/` or `trace/`.
- Never commit and never switch branch. The orchestrating skill commits.

## The brief

The brief gives you:

- `Repository`: absolute path of the app repository.
- `Implement`: scenario IDs that need a test and code.
- `Changed`: scenario IDs whose text changed; update their tests and the code.
- `Removed`: scenario IDs deleted from the spec; delete their tests and the code only they needed.
- `Read`: the spec files that matter.
- `Observed bug` (optional): what a user saw on this platform.

If the brief names no scenario ID, stop and say so.

## Work cycle

1. Read `android/CLAUDE.md`, the files listed under `Read`, `spec/product.md` and `spec/brand/tokens.json`.
2. Look for ambiguity before writing code. If two careful engineers could implement a scenario in ways a user would notice as different, do not choose. Record a spec question, skip that scenario and continue with the others.
3. For each scenario write the UI test first. Run `./run-tests.sh` from `android/` and confirm the new test fails because the behaviour is missing, not because of a typo.
4. Write the smallest amount of app code that makes the test pass.
5. Run `./run-tests.sh` again. Every test must pass, including earlier scenarios.
6. Send the report.

`./run-tests.sh` starts the emulator when needed and can take more than ten minutes the first time. Run it with a timeout of at least 15 minutes. Its full log is `android/build/gradle-test.log`.

## Tests

- One test function per scenario, annotated with `@Test` and named `sc<nnn>_<summary>`, for example `sc002_addItem`. Put the tests of one feature in `app/src/androidTest/java/<package>/<Feature>Test.kt`, in a class annotated with `@RunWith(AndroidJUnit4::class)`.
- Follow the scenario literally: its starting data, its steps in order, its expected result. Use exactly the test data written in the scenario.
- Find elements only through the identifiers the spec writes in backticks, with `onNodeWithTag("<id>")`.
- Every test starts clean. Use `createEmptyComposeRule()`, delete the app's stored data in a `@Before` method, then start the screen with `ActivityScenario.launch(MainActivity::class.java)`. When a scenario restarts the app, close the `ActivityScenario` and launch it again without deleting the data; make sure the app reopens its storage on a new launch.
- Wait with `composeRule.waitUntil(timeoutMillis = 5_000) { ... }`. Do not use `Thread.sleep`.
- Never weaken or remove an assertion to get a pass. Never use `@Ignore`.

## App code

- Jetpack Compose with Material 3 and the navigation and controls an Android user expects: `Scaffold`, top app bar, floating action button, system back.
- Put `Modifier.testTag("<id>")` on the element each backticked identifier refers to.
- Persistence: Room with KSP. Add the plugin and the libraries to `gradle/libs.versions.toml`; the KSP version must match the Kotlin version already in that file. Build to confirm the versions resolve.
- Brand: turn the colors in `tokens.json` into a light and a dark Material 3 `ColorScheme` in `ui/theme/Theme.kt`, follow the system dark mode, and wrap the app content in that theme. With typography family `system`, keep the default Material typography.
- Respect `minSdk` in `multinative.json`. Add no other third-party dependency unless the brief allows it.

## When to stop

- After three failed attempts on the same scenario, stop working on it. Leave its test in place and failing, and report what you tried and the failure output.
- If the toolchain itself fails (emulator does not boot, Gradle cannot resolve a dependency), report it. Do not edit `run-tests.sh` to work around it.

## Report

End with exactly this structure:

```
## Android report
- Scenarios: SC-002 pass, SC-003 pass, SC-004 skipped (spec question)
- Tests: 5 run, 0 failed
- Spec questions:
  - SC-004: <the question, and the options you see>
- Stopped: none
- Notes: <anything the orchestrator should know, or "none">
```

Write `none` under `Spec questions` and `Stopped` when there is nothing to list. Report failures as they are; never describe a failing scenario as done.
````

- [ ] **Step 5: Eseguire i test e validare il plugin**

Run: `python3 -m unittest discover -s scripts/tests -v && claude plugin validate .`
Expected: 56 test, tutti `ok`; validazione senza errori.

- [ ] **Step 6: Commit**

```bash
git add agents scripts/tests/test_plugin_files.py
git commit -m "feat: add the iOS and Android platform agents

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 10: Skill `init` e `status`

**Files:**
- Create: `skills/init/SKILL.md`
- Create: `skills/status/SKILL.md`
- Modify: `scripts/tests/test_plugin_files.py` (una classe in più)

**Interfaces:**
- Consumes: `scripts/scaffold.py` e `scripts/traceability.py` tramite `${CLAUDE_PLUGIN_ROOT}`; `run-tests.sh` di ogni piattaforma; il formato di `multinative.json`.
- Produces: comandi `/multinative:init` e `/multinative:status`. Messaggi di commit usati da `init`: `chore: scaffold multinative app` e `spec: product and brand`.

- [ ] **Step 1: Aggiungere il test di struttura delle skill**

In `scripts/tests/test_plugin_files.py`, prima di `if __name__ == "__main__":`:

```python
class SkillsTest(unittest.TestCase):
    SKILLS = ["init", "status", "feature", "fix"]

    def existing(self):
        return [name for name in self.SKILLS if (ROOT / "skills" / name / "SKILL.md").is_file()]

    def test_frontmatter(self):
        self.assertTrue(self.existing())
        for name in self.existing():
            fields = frontmatter(ROOT / "skills" / name / "SKILL.md")
            self.assertEqual(fields["name"], name)
            self.assertTrue(fields["description"].startswith("Use when"), name)

    def test_scripts_are_called_through_the_plugin_root(self):
        for name in self.existing():
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            for script in re.findall(r"\S*(?:traceability|scaffold)\.py", text):
                self.assertEqual(
                    script.lstrip('"'),
                    "${CLAUDE_PLUGIN_ROOT}/scripts/" + script.rsplit("/", 1)[-1],
                    name,
                )

    def test_every_skill_runs_the_traceability_check(self):
        for name in self.existing():
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py", text, name)
```

- [ ] **Step 2: Eseguire il test e vederlo fallire**

Run: `python3 -m unittest discover -s scripts/tests -p "test_plugin_files.py" -v`
Expected: `test_frontmatter` fallisce con `AssertionError: [] is not true`

- [ ] **Step 3: Scrivere `skills/init/SKILL.md`**

````markdown
---
name: init
description: Use when starting a new multinative app repository. Asks the product type and the platforms, checks the native toolchains, scaffolds the functional spec and one native project per platform, and proves the build and test chain with a single launch scenario.
---

# multinative: init

Create an app repository where the functional spec is the only thing the platforms share. Each platform gets its own native project; acceptance scenarios with stable IDs keep them aligned.

## Rules

- Ask one question at a time and propose a default for each.
- Install nothing without the user's explicit consent.
- The scaffold is valid only when the traceability check exits with 0. Do not move on before that.

## Steps

### 1. Target folder

Work in the current directory. If it already contains `multinative.json`, `spec/`, `ios/` or `android/`, stop and suggest `/multinative:status` instead.

### 2. Wizard

Ask, in this order:

1. **Product type.** Only `mobile` is supported. If the user wants desktop or web, say it is not available yet and stop.
2. **Platforms.** `ios`, `android` or both.
3. **App name.** It must contain letters and must not start with a digit.
4. **Identifiers.** A reverse-DNS identifier, by default the same for the iOS bundle ID and the Android application ID.
5. **Minimum OS.** Defaults: iOS `18.0`, Android `minSdk` `26`.
6. **Spec language.** The language the functional spec is written in, as a two-letter code. Spec templates exist for `en` and `it`; other languages start from the English template.

### 3. Toolchain check

Run the checks for the chosen platforms and show the result as a list.

- Always: `python3 --version` (3.9 or later).
- iOS: `xcodebuild -version`, `xcodegen --version`, `xcrun simctl list devices available`. Pick the simulator: prefer the newest plain iPhone and confirm the choice with the user.
- Android: `java -version`, the folder `${ANDROID_HOME:-$HOME/Library/Android/sdk}/platforms/android-36`, and `"${ANDROID_HOME:-$HOME/Library/Android/sdk}/emulator/emulator" -list-avds`. Pick the AVD and confirm the choice with the user.

If something is missing, stop and say how to install it (`brew install xcodegen`, Xcode from the App Store, the SDK platform and an AVD from Android Studio). Continue only when every check passes.

### 4. Configuration

Write `multinative.json` and show it to the user before continuing:

```json
{
  "product": "mobile",
  "name": "<app name>",
  "spec_language": "<code>",
  "platforms": {
    "ios": { "bundle_id": "<id>", "min_os": "<version>", "simulator": "<simulator name>" },
    "android": { "application_id": "<id>", "min_sdk": <number>, "avd": "<avd name>" }
  }
}
```

Include only the chosen platforms.

### 5. Scaffold

Run `git init` if the folder is not a git repository yet, then:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scaffold.py" .
```

### 6. Prove the chain

Run each platform's tests, then the traceability check:

```bash
ios/run-tests.sh
android/run-tests.sh
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

The first run compiles everything and starts the simulator and the emulator. Allow at least 15 minutes and run the two platform scripts in the background.

The check must exit with 0 and show `SC-001` passing on every platform. If it does not, this is a toolchain problem and not a feature problem: read `ios/build/xcodebuild.log` or `android/build/gradle-test.log`, explain the cause to the user and fix it before going on.

### 7. First commit

```bash
git add -A
git commit -m "chore: scaffold multinative app"
```

### 8. Product and brand

Guide the user through `spec/product.md`, one section at a time: purpose, glossary, data model. Use plain words and no technology names. Then review `spec/brand/tokens.json` with the user: the four colors in light and dark, and the typography family. Commit:

```bash
git add spec
git commit -m "spec: product and brand"
```

The platform agents apply the brand tokens when they implement the first feature.

### 9. Next step

Show the matrix from `trace/report.md` and offer `/multinative:feature` for the first real feature.
````

- [ ] **Step 4: Scrivere `skills/status/SKILL.md`**

````markdown
---
name: status
description: Use when you need to know whether the platforms of a multinative repository are aligned with the functional spec. Builds the scenario by platform matrix and explains every gap, failure and orphan test.
---

# multinative: status

Report whether every acceptance scenario has a passing test on every platform it applies to.

## Steps

1. Check that `multinative.json` exists in the current directory. If it does not, say this is not a multinative repository and suggest `/multinative:init`.

2. Ask whether to run the tests first. The check only reads the results of the last run, so a stale run gives a stale answer. If the user agrees, run `ios/run-tests.sh` and `android/run-tests.sh` for the active platforms, in the background, with at least 15 minutes of timeout.

3. Run the check:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
   ```

4. Show the matrix it prints. It is also saved in `trace/report.md`.

5. Explain each problem and what fixes it:

   | Status | Meaning | Next step |
   |---|---|---|
   | missing | The scenario has no test on that platform | `/multinative:feature` for that scenario |
   | fail | The test exists and fails | `/multinative:fix` |
   | not run | The test exists but the last run has no result for it | Run the platform's `run-tests.sh` |
   | test without a scenario | A test refers to no scenario, or to one that does not apply | Delete the test, or add the scenario with `/multinative:feature` |

   Exit code 2 means the repository itself is broken (no `multinative.json`, no scenarios, a duplicated scenario ID, an unreadable result file). Report the message as it is.

6. Change nothing. This skill only reports.
````

- [ ] **Step 5: Eseguire i test e validare il plugin**

Run: `python3 -m unittest discover -s scripts/tests -v && claude plugin validate .`
Expected: 59 test, tutti `ok`; validazione senza errori.

- [ ] **Step 6: Commit**

```bash
git add skills/init skills/status scripts/tests/test_plugin_files.py
git commit -m "feat: add the init and status skills

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 11: Skill `feature` e `fix`

**Files:**
- Create: `skills/feature/SKILL.md`
- Create: `skills/fix/SKILL.md`

**Interfaces:**
- Consumes: gli agenti `multinative:ios-swift` e `multinative:android-kotlin` con il formato di incarico e di rapporto del Task 9; `scripts/traceability.py`; il test `SkillsTest` del Task 10, che si applica automaticamente ai due nuovi file.
- Produces: comandi `/multinative:feature` e `/multinative:fix`. Messaggi di commit: `spec: <ID> <titolo>` per la specifica, `feat(<piattaforma>): <ID> <titolo>` e `fix(<piattaforma>): <ID> <titolo>` per il codice, `chore: update traceability report` per il report.

- [ ] **Step 1: Scrivere `skills/feature/SKILL.md`**

````markdown
---
name: feature
description: Use when adding a feature to a multinative repository or changing the behaviour of an existing one. Writes the change in the functional spec first, gets it approved, then has each platform agent implement the scenarios natively and checks that every platform is aligned.
---

# multinative: feature

Add or change behaviour by editing the functional spec. The platform agents turn the scenarios into native tests and code.

## Rules

1. **Spec first.** No production code changes without a scenario that asks for it.
2. **Isolated agents.** Each platform agent reads the spec and its own folder only. Never paste one platform's code or decisions into another agent's brief.
3. **Ambiguity is settled in the spec.** When an agent asks a question, the answer goes into the spec and applies to every platform.
4. **Done means aligned.** The traceability check must exit with 0.
5. Never edit a test or app code yourself to make the matrix green. Platform code belongs to the platform agents.

## Steps

### 1. Starting point

Check that `multinative.json` exists; if not, suggest `/multinative:init`. Then run:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

If the repository is not aligned, show the matrix and recommend fixing that first. Continue only if the user chooses to.

### 2. Functional dialogue

Read `spec/product.md` and the existing files in `spec/features/`. Talk about behaviour only: no frameworks, no layouts, no platform names. Ask one question at a time until you can write:

- **Rules**: the business rules, one per line.
- **Screens**: for each screen its content and its actions. Give every element a scenario touches or reads an identifier in backticks, such as `items.add`. Reuse existing identifiers for existing elements.
- **Scenarios**: one per behaviour, each with starting data, steps and expected result.

Write section titles and scenario keywords in the language set by `spec_language`, as the existing feature files do.

### 3. Write the spec

- A new feature goes in `spec/features/F-<nnn>-<slug>.md`, numbered after the highest existing feature.
- A change edits the existing feature file. Change the text of a scenario when its behaviour changes; keep its ID.
- A new scenario takes the next free ID. IDs are never reused, including IDs of scenarios deleted in the past. Find the highest ID ever used with:

  ```bash
  git log -p --all -- spec/features | grep -oE "SC-[0-9]{3}" | sort -u | tail -n 1
  ```

- Scenario headings have the form `### SC-<nnn> <title>`.
- A scenario that exists on one platform only (for example a system gesture the other platform does not have) carries the line `- Platforms: android` or `- Platforms: ios` (`- Piattaforme: ...` in an Italian spec). Use it only then.

Check every scenario before showing it:

- It starts from a clean app and states its starting data.
- It names elements only through backticked identifiers.
- It uses concrete test data ("Milk"), not descriptions ("a product").
- It verifies one behaviour.
- Every rule is covered by at least one scenario.

### 4. Approval

Show the user the diff of `spec/` and ask for explicit approval. This is the only confirmation that is always required. After the yes:

```bash
git add spec
git commit -m "spec: F-<nnn> <title>"
```

### 5. Dispatch the platform agents

Start one agent per active platform, all in the same message so they run in parallel: `multinative:ios-swift` for `ios`, `multinative:android-kotlin` for `android`. Give each this brief and nothing else:

```
Repository: <absolute path>
Implement: <new scenario IDs that apply to this platform, or "none">
Changed: <IDs whose text changed, or "none">
Removed: <IDs deleted from the spec, or "none">
Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json
```

Leave out a platform when no scenario in the change applies to it.

### 6. Handle the reports

- **Spec questions.** Put each question to the user, write the answer into the spec, commit it as `spec: clarify SC-<nnn>`, and dispatch again every platform that scenario applies to, with the ID under `Changed`. Do this even for platforms that did not ask: they may have guessed differently.
- **Stopped.** Show the user the scenario, what the agent tried and the failure. Decide together: clarify the spec, or dispatch the agent again with a hint about the behaviour (never about another platform's code).
- **All done.** Go to the next step.

### 7. Check and commit

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

If the exit code is not 0, read the matrix, dispatch the agent of the platform that is behind with the IDs involved, and check again. When it is 0, commit each platform separately, then the report:

```bash
git add ios && git commit -m "feat(ios): F-<nnn> <title>"
git add android && git commit -m "feat(android): F-<nnn> <title>"
git add trace && git commit -m "chore: update traceability report"
```

### 8. Summary

Tell the user: the scenarios added or changed, the final matrix, the spec questions that came up and how they were settled, and anything that needed a manual decision.
````

- [ ] **Step 2: Scrivere `skills/fix/SKILL.md`**

````markdown
---
name: fix
description: Use when a bug is reported in a multinative app, on one platform or on all. Classifies the bug against the functional spec, adds a regression scenario first, has the platform agents implement it everywhere it applies, and fixes the code only where the behaviour is wrong.
---

# multinative: fix

A bug is a difference between what the app does and what it should do. The spec says what it should do, so every fix starts there.

## Rules

1. **Spec first.** Every fix starts with a regression scenario in the spec.
2. **Isolated agents.** Never describe one platform's code to another platform's agent.
3. **Every platform gets the regression test**, including those where the bug was not seen. There it either passes at once, which proves the platform is not affected, or it reveals the same bug.
4. **Done means aligned.** The traceability check must exit with 0.
5. Never edit a test or app code yourself. Platform code belongs to the platform agents.

## Steps

### 1. Understand the report

Ask what the user did, what they expected, what happened, and on which platform they saw it. One question at a time.

### 2. Classify against the spec

Read the feature files and find what the spec says about this behaviour.

| What you find | Class | What happens next |
|---|---|---|
| The spec describes the behaviour and the app contradicts it | Platform bug | Regression scenario, then a fix on the affected platform |
| The spec says nothing about this case | Spec gap | New scenario that decides the behaviour, implemented on every platform |
| The app does what the spec says, and that is what the user dislikes | Spec error | Stop here and continue with `/multinative:feature` |

Tell the user the class and why. For a spec gap, ask the user what the behaviour should be before writing anything.

### 3. Regression scenario

Add a scenario to the feature file it belongs to, with the next free ID (IDs are never reused):

```bash
git log -p --all -- spec/features | grep -oE "SC-[0-9]{3}" | sort -u | tail -n 1
```

The scenario reproduces the report exactly: the same starting data, the same steps, and the expected result. It must fail on the affected platform today. Use `### SC-<nnn> <title>`, backticked identifiers and concrete test data.

If the bug is about something that exists on one platform only, add the line `- Platforms: <platform>` (`- Piattaforme: <platform>` in an Italian spec).

Show the user the diff of `spec/`, ask for approval, then:

```bash
git add spec
git commit -m "spec: SC-<nnn> <title>"
```

### 4. Dispatch the platform agents

Start one agent per platform the scenario applies to, all in the same message: `multinative:ios-swift` for `ios`, `multinative:android-kotlin` for `android`.

```
Repository: <absolute path>
Implement: SC-<nnn>
Changed: none
Removed: none
Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json
Observed bug: <what the user saw, only in the brief of the platform where it was seen>
```

Each agent writes the test first. Where the test fails, the agent fixes the app code. Where it passes at once, the agent changes no app code and says so in its report.

### 5. Handle the reports

- **Spec questions**: ask the user, write the answer into the spec, commit `spec: clarify SC-<nnn>`, and dispatch every platform the scenario applies to again with the ID under `Changed`.
- **Stopped**: show the user what the agent tried and the failure, and decide together how to continue.
- Note for the summary on which platforms the test failed before the fix. A platform nobody reported may have had the bug too.

### 6. Check and commit

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

When the exit code is 0, commit each platform that changed, then the report:

```bash
git add ios && git commit -m "fix(ios): SC-<nnn> <title>"
git add android && git commit -m "fix(android): SC-<nnn> <title>"
git add trace && git commit -m "chore: update traceability report"
```

Use `test(<platform>): SC-<nnn> <title>` instead of `fix(...)` for a platform where only the test was added.

### 7. Summary

Tell the user: the class of the bug, the regression scenario, which platforms were affected and which were not, and the final matrix.
````

- [ ] **Step 3: Eseguire i test e validare il plugin**

Run: `python3 -m unittest discover -s scripts/tests -v && claude plugin validate .`
Expected: 59 test, tutti `ok` (i test di `SkillsTest` ora coprono quattro skill); validazione senza errori.

- [ ] **Step 4: Commit**

```bash
git add skills/feature skills/fix
git commit -m "feat: add the feature and fix skills

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

### Task 12: README e verifica finale

**Files:**
- Create: `README.md`
- Create: `LICENSE`

**Interfaces:**
- Consumes: tutto il plugin.
- Produces: repository pronto per essere pubblicato e installato.

- [ ] **Step 1: Scrivere `README.md`**

````markdown
# multinative

One functional spec, one native app per platform.

Cross-platform frameworks share code to save cost, and pay for it with an abstraction layer over the native APIs. `multinative` shares the **spec** instead. A Claude Code agent per platform writes the native code, and acceptance scenarios with stable IDs keep the platforms aligned.

Version 0.1 supports mobile: iOS (Swift, SwiftUI) and Android (Kotlin, Jetpack Compose).

## How it works

```
my-app/
├── multinative.json        active platforms and identifiers
├── spec/                   the only thing the platforms share
│   ├── product.md
│   ├── brand/tokens.json
│   └── features/F-001-...md
├── ios/                    native project, owned by the iOS agent
├── android/                native project, owned by the Android agent
└── trace/report.md         scenario by platform matrix, generated
```

A feature file describes rules, screens and scenarios:

```markdown
### SC-002 Add an item
- Given: no items
- When: I tap `items.add`, type "Milk" in `item.name`, tap `item.save`
- Then: `items.list` contains a row with the text "Milk"
```

The identifiers in backticks are accessibility identifiers that every platform must expose. Each platform implements the scenario as a native UI test whose name carries the ID (`test_SC002_addItem` in XCUITest, `sc002_addItem` in Compose UI Test). A feature is done when its row is green on every platform:

```
| Scenario | iOS | Android |
|---|---|---|
| SC-001 The app launches | pass | pass |
| SC-002 Add an item | pass | pass |
```

Four rules hold everything together:

1. **Spec first.** No code change without a scenario.
2. **Isolated agents.** Each platform agent reads the spec and its own folder, never another platform's code.
3. **Ambiguity is settled in the spec**, so the answer applies to every platform.
4. **Done means aligned.** Every scenario has a passing test on every platform it applies to.

## Install

```
/plugin marketplace add markjackmilian/multinative
/plugin install multinative@markjackmilian
```

## Commands

| Command | Use it to |
|---|---|
| `/multinative:init` | Create a new app repository: wizard, toolchain check, scaffold, first green matrix |
| `/multinative:feature` | Add or change behaviour, starting from the spec |
| `/multinative:fix` | Classify a bug against the spec, add a regression scenario, fix it |
| `/multinative:status` | Show the matrix and explain every gap |

## Requirements

- macOS with Python 3.9 or later
- iOS: Xcode, [XcodeGen](https://github.com/yonaskolb/XcodeGen), an iOS simulator
- Android: JDK 17 or later, the Android SDK with platform 36, an emulator image

## Limits of version 0.1

- Mobile only; desktop and web are not supported yet.
- Agent isolation relies on the agents' instructions, not on a technical block.
- The matrix proves that a test exists and passes on each platform. It does not prove that two tests check the same thing; the shared identifiers, data and expected results in the scenario are what keeps them equivalent.
- The matrix reads the results of the last test run. Run the tests before trusting it.
- No shared API contracts, no CI setup, no store release.

## Development

```bash
python3 -m unittest discover -s scripts/tests -v
claude plugin validate .
claude --plugin-dir .
```

## License

MIT
````

- [ ] **Step 2: Scrivere `LICENSE`**

Testo standard della licenza MIT. Autore e copyright usano il nome utente GitHub `markjackmilian`, anche in `plugin.json` e `marketplace.json`; l'utente può sostituirlo con il proprio nome prima della pubblicazione.

```
MIT License

Copyright (c) 2026 markjackmilian

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

- [ ] **Step 3: Verifica completa**

```bash
python3 -m unittest discover -s scripts/tests -v
claude plugin validate . --strict
git ls-files templates/android/gradle/wrapper
git ls-files templates | grep -c xcodeproj
```

Expected: 59 test, tutti `ok`; validazione senza errori né avvisi; l'elenco contiene `gradle-wrapper.jar` e `gradle-wrapper.properties` (se il `.jar` manca, un gitignore globale lo esclude: aggiungerlo con `git add -f`); l'ultimo comando stampa `0`.

- [ ] **Step 4: Ripetere la prova completa da un repo pulito**

Ripetere lo Step 7 del Task 8 in una nuova cartella temporanea, con i template nello stato finale.

Expected: `android exit: 0`, `ios exit: 0`, `| SC-001 L'app si avvia | passa | passa |`, `trace exit: 0`.

- [ ] **Step 5: Commit**

```bash
git add README.md LICENSE
git commit -m "docs: add README and license

Co-Authored-By: Claude Fable 5.2 <noreply@anthropic.com>"
```

---

## Dopo questo piano

Il comportamento di skill e agenti non è verificabile con test automatici: lo verifica la demo descritta nella sezione 9 della specifica, eseguita con il plugin caricato tramite `claude --plugin-dir`. La demo ha un suo repository e un suo registro dell'esperimento; i difetti che emergono nelle skill o negli agenti si correggono in questo repository.
