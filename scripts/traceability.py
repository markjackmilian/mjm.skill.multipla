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
SCENARIO_LIKE_HEADING = re.compile(r"^#{1,6}\s+SC-")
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
    if not isinstance(document, dict):
        raise TraceError("%s does not contain a JSON object" % path)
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
        test_func=re.compile(
            r"@Test(?:\([^)]*\))?\s+(?:@\w+(?:\([^)]*\))?\s+)*"
            r"(?:(?:public|internal)\s+)?fun\s+(\w+)\s*\("
        ),
        read_results=read_junit_xml,
    ),
}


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
    for path in sorted(repo.glob(platform.test_glob)):
        source = _strip_comments(path.read_text(encoding="utf-8"))
        for match in platform.test_func.finditer(source):
            name = match.group(1)
            scenario = TEST_SCENARIO_ID.search(name)
            tests[name] = "SC-" + scenario.group(1) if scenario else None
    return tests
