#!/usr/bin/env python3
"""Traceability matrix for a multipla app repository.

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

import platforms as catalog
from platforms import Platform

PASS = "pass"
FAIL = "fail"
MISSING = "missing"
NOT_RUN = "not_run"
NOT_APPLICABLE = "n/a"

SCENARIO_HEADING = re.compile(r"^###\s+SC-(\d{3})\s+(.*\S)\s*$")
# Near misses such as "###SC-002", "### sc-003" or "### SC 004" must not vanish silently.
SCENARIO_LIKE_HEADING = re.compile(
    r"^#{1,6}\s+SC-|(?i:^\s{0,3}#{1,6}\s*SC[-_ ]?\d)"
)
ANY_HEADING = re.compile(r"^#{1,6}\s")
PLATFORMS_LINE = re.compile(
    r"^\s*-\s*(?:Piattaforme|Platforms)\s*:\s*(.+?)\s*$", re.IGNORECASE
)


# One kind of error for everything that is wrong with the app repository.
TraceError = catalog.RepositoryError


def read_source(path: Path) -> str:
    """Read a spec or test file, naming it when it is not UTF-8."""
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise TraceError("%s is not valid UTF-8: %s" % (path, error))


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
        for line in read_source(path).splitlines():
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
            if SCENARIO_LIKE_HEADING.match(line):
                raise TraceError(
                    "malformed scenario heading in %s: %s" % (path.name, line.strip())
                )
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


# SC001, sc_001 and, where the name of a test is a sentence, SC-001. The ID starts a word:
# after a letter only as capital SC following a lowercase one, as in testSC001Launch.
TEST_SCENARIO_ID = re.compile(
    r"(?:(?<![A-Za-z])[Ss][Cc]|(?<![A-Z])SC)[_-]?(\d{3})(?!\d)"
)

_SEVERITY = {PASS: 0, NOT_RUN: 1, FAIL: 2}
_XCRESULT_OUTCOME = {"Passed": PASS, "Failed": FAIL}


def _worst(previous: Optional[str], outcome: str) -> str:
    if previous is None or _SEVERITY[outcome] > _SEVERITY[previous]:
        return outcome
    return previous


def read_xcresult_json(path: Path) -> Dict[str, str]:
    """Outcomes from `xcrun xcresulttool get test-results tests`, saved in one JSON file."""
    if not path.is_file():
        return {}
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise TraceError("%s is not valid JSON: %s" % (path, error))
    if not isinstance(document, dict):
        raise TraceError("%s does not contain a JSON object" % path)
    outcomes: Dict[str, str] = {}

    def walk(parent: dict, key: str) -> None:
        nodes = parent.get(key, [])
        if not isinstance(nodes, list):
            raise TraceError("%s: %s is not a list" % (path, key))
        for node in nodes:
            if not isinstance(node, dict):
                raise TraceError("%s: %s contains an item that is not an object" % (path, key))
            if node.get("nodeType") == "Test Case":
                result = node.get("result", "")
                if not isinstance(result, str):
                    raise TraceError("%s: the result of a test case is not a string" % path)
                name = str(node.get("name", "")).split("(")[0]
                outcome = _XCRESULT_OUTCOME.get(result, NOT_RUN)
                outcomes[name] = _worst(outcomes.get(name), outcome)
            walk(node, "children")

    walk(document, "testNodes")
    return outcomes


def read_junit_xml(base: Path) -> Dict[str, str]:
    """Outcomes from every JUnit XML file under a folder."""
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


# How to read the outcomes a platform's run-tests.sh leaves, by the format its contract names.
READERS: Dict[str, Callable[[Path], Dict[str, str]]] = {
    "xcresult": read_xcresult_json,
    "junit": read_junit_xml,
}

# The platforms the plugin ships a pack for. An app may have others, with their own contract.
PLATFORMS: Dict[str, Platform] = {platform.key: platform for platform in catalog.CATALOG}


def read_results(repo: Path, platform: Platform) -> Dict[str, str]:
    """Test name -> outcome, from the last run of a platform's tests."""
    return READERS[platform.results_format](repo / platform.results)


# String literals are matched first so that "https://x" or "image/*" is not a comment.
_STRING_OR_COMMENT = re.compile(
    r'(?P<string>"""[\s\S]*?"""|"(?:\\.|[^"\\\n])*")|/\*[\s\S]*?\*/|//[^\n]*'
)


def _strip_comments(text: str) -> str:
    """Replace Swift and Kotlin comments with a space, leaving string literals alone."""
    return _STRING_OR_COMMENT.sub(lambda match: match.group("string") or " ", text)


def find_tests(repo: Path, platform: Platform) -> Dict[str, Optional[str]]:
    """Map every test function of a platform to the scenario id in its name."""
    tests: Dict[str, Optional[str]] = {}
    try:
        paths = sorted(repo.glob(platform.test_glob))
    except ValueError as error:
        raise TraceError("the tests of %s cannot be listed: %s" % (platform.key, error))
    for path in paths:
        if not path.is_file():
            continue
        source = read_source(path)
        if platform.c_comments:
            source = _strip_comments(source)
        for match in platform.test_func.finditer(source):
            # A pattern may offer several ways to write a name: the group that matched is it.
            name = next((group for group in match.groups() if group), None)
            if name is None:
                continue
            scenario = TEST_SCENARIO_ID.search(name)
            tests[name] = "SC-" + scenario.group(1) if scenario else None
    return tests


load_config = catalog.load_config
active_platforms = catalog.active_platforms


def applies(scenario: Scenario, platform_key: str) -> bool:
    return scenario.platforms is None or platform_key in scenario.platforms


def outcome_of(test: str, results: Dict[str, str]) -> str:
    """The outcome of a test found in the sources.

    Most runners report a test under the name it has in the source. Some add the
    class or the file in front of it, so a result whose name contains the whole
    name of the test counts too.
    """
    if test in results:
        return results[test]
    whole = re.compile(r"(?<!\w)%s(?!\w)" % re.escape(test))
    outcome: Optional[str] = None
    for name, result in results.items():
        if whole.search(name):
            outcome = _worst(outcome, result)
    return outcome or NOT_RUN


def cell_status(
    scenario: Scenario, platform_key: str, test_names: List[str], results: Dict[str, str]
) -> str:
    if not applies(scenario, platform_key):
        return NOT_APPLICABLE
    if not test_names:
        return MISSING
    outcomes = [outcome_of(name, results) for name in test_names]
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


def check_restrictions(scenarios: List[Scenario], platforms: List[Platform]) -> None:
    """Reject empty restrictions and names that are neither a pack nor a platform of the app."""
    known = set(PLATFORMS) | {platform.key for platform in platforms}
    for scenario in scenarios:
        if scenario.platforms is None:
            continue
        if not scenario.platforms:
            raise TraceError("%s has an empty platform restriction" % scenario.id)
        unknown = sorted(scenario.platforms - known)
        if unknown:
            raise TraceError(
                "%s is restricted to an unknown platform: %s" % (scenario.id, ", ".join(unknown))
            )


def build_matrix(repo: Path) -> Matrix:
    platforms = active_platforms(load_config(repo))
    scenarios = parse_scenarios(repo)
    if not scenarios:
        raise TraceError("no scenarios found in spec/features")
    check_restrictions(scenarios, platforms)
    known = {scenario.id: scenario for scenario in scenarios}
    rows: List[Tuple[Scenario, Dict[str, str]]] = [(scenario, {}) for scenario in scenarios]
    orphans: Dict[str, List[str]] = {}
    for platform in platforms:
        results = read_results(repo, platform)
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


def discard_report(output: Path) -> None:
    """Remove an earlier report, which must not be read as the current state."""
    try:
        output.unlink()
    except OSError:
        pass  # Usually there is none; the exit code already says there is no matrix.


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Write trace/report.md for a multipla app repository."
    )
    parser.add_argument(
        "repo", nargs="?", default=".", help="app repository (default: current directory)"
    )
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    output = repo / "trace" / "report.md"
    try:
        matrix = build_matrix(repo)
        report = render(matrix, str(load_config(repo).get("spec_language", "en")))
        output.parent.mkdir(exist_ok=True)
        output.write_text(report, encoding="utf-8")
    except (TraceError, OSError) as error:
        discard_report(output)
        print("traceability: %s" % error, file=sys.stderr)
        return 2
    print(report)
    return 0 if matrix.ok else 1


if __name__ == "__main__":
    sys.exit(main())
