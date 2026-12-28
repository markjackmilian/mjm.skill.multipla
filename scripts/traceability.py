#!/usr/bin/env python3
"""Traceability matrix for a multipla app repository.

Reads the spec, the native test sources and the latest test results, then
writes trace/report.md. It never runs tests.

A pass counts only for the code and for the text it was obtained with. Results
older than the platform's code are outdated until the tests run again. A scenario
whose text changed is outdated until its test has been checked against the new
text, which --confirm records in trace/confirmed.json.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

import platforms as catalog
from platforms import Platform

PASS = "pass"
FAIL = "fail"
MISSING = "missing"
NOT_RUN = "not_run"
NOT_APPLICABLE = "n/a"
OUTDATED = "outdated"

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
    # What the scenario says, without its title and its platform restriction.
    text: List[str] = field(default_factory=list)

    @property
    def digest(self) -> str:
        """Identifies the text of the scenario; spacing does not count."""
        lines = [" ".join(line.split()) for line in self.text]
        text = "\n".join(line for line in lines if line)
        return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def parse_scenarios(repo: Path) -> List[Scenario]:
    """Read every `### SC-nnn Title` heading under spec/features."""
    scenarios: List[Scenario] = []
    defined_in: Dict[str, str] = {}
    features = repo / "spec" / "features"
    for path in sorted(features.glob("**/*.md")):
        file = path.relative_to(features).as_posix()
        current: Optional[Scenario] = None
        for line in read_source(path).splitlines():
            heading = SCENARIO_HEADING.match(line)
            if heading:
                scenario_id = "SC-" + heading.group(1)
                if scenario_id in defined_in:
                    raise TraceError(
                        "%s is defined twice: %s and %s"
                        % (scenario_id, defined_in[scenario_id], file)
                    )
                defined_in[scenario_id] = file
                current = Scenario(id=scenario_id, title=heading.group(2), file=file)
                scenarios.append(current)
                continue
            if SCENARIO_LIKE_HEADING.match(line):
                raise TraceError(
                    "malformed scenario heading in %s: %s" % (file, line.strip())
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
                else:
                    current.text.append(line)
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


def _junit_files(base: Path) -> List[Path]:
    return sorted(base.glob("**/*.xml"))


def read_junit_xml(base: Path) -> Dict[str, str]:
    """Outcomes from every JUnit XML file under a folder."""
    outcomes: Dict[str, str] = {}
    for path in _junit_files(base):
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


def list_test_files(repo: Path, platform: Platform) -> List[Path]:
    try:
        return [path for path in sorted(repo.glob(platform.test_glob)) if path.is_file()]
    except ValueError as error:
        raise TraceError("the tests of %s cannot be listed: %s" % (platform.key, error))


def find_tests(repo: Path, platform: Platform) -> Dict[str, Optional[str]]:
    """Map every test function of a platform to the scenario id in its name."""
    tests: Dict[str, Optional[str]] = {}
    for path in list_test_files(repo, platform):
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


def _modified(path: Path) -> Optional[int]:
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return None


def _run_time(repo: Path, platform: Platform) -> Optional[int]:
    """When the last run left its outcomes, or None when there are none.

    The oldest file decides: one left behind by an earlier run is not of this one.
    """
    base = repo / platform.results
    paths = _junit_files(base) if platform.results_format == "junit" else [base]
    times = [moment for moment in map(_modified, paths) if moment is not None]
    return min(times) if times else None


def _files_in_git(repo: Path, key: str) -> List[str]:
    """The files of a platform git tracks or would track, also those deleted since."""
    try:
        listed = subprocess.run(
            ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", key],
            cwd=str(repo),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        )
    except OSError:
        return []
    if listed.returncode != 0:
        return []
    return [os.fsdecode(name) for name in listed.stdout.split(b"\0") if name]


def _is_app_or_test_code(name: str, platform: Platform) -> bool:
    """Leave out what a run writes, notes such as CLAUDE.md, and hidden files."""
    written = (platform.results,) + platform.logs
    if platform.captures:
        written += (platform.captures,)
    if any(name == path or name.startswith(path.rstrip("/") + "/") for path in written):
        return False
    return not name.endswith(".md") and not any(part.startswith(".") for part in name.split("/"))


def changed_since_the_run(repo: Path, platform: Platform) -> Optional[str]:
    """A file of the platform that changed after its last test run, if there is one.

    Git says which files are the platform's own and which are build output. Without
    git only the test files are known.
    """
    run = _run_time(repo, platform)
    if run is None:
        return None
    names = set(_files_in_git(repo, platform.key))
    names.update(path.relative_to(repo).as_posix() for path in list_test_files(repo, platform))
    for name in sorted(names):
        if not _is_app_or_test_code(name, platform):
            continue
        path = repo / name
        moment = _modified(path)
        while moment is None and path != repo:
            # A deleted file: the folder it was in says when.
            path = path.parent
            moment = _modified(path)
        if moment is not None and moment > run:
            return name
    return None


# Scenario ID -> platform key -> digest of the text the platform's test was checked against.
Records = Dict[str, Dict[str, str]]
RECORDS = "trace/confirmed.json"


def read_records(repo: Path) -> Records:
    path = repo / RECORDS
    if not path.is_file():
        return {}
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise TraceError("%s is not valid JSON: %s" % (RECORDS, error))
    if not isinstance(records, dict) or not all(
        isinstance(digests, dict) and all(isinstance(digest, str) for digest in digests.values())
        for digests in records.values()
    ):
        raise TraceError("%s must map each scenario to its platforms" % RECORDS)
    return records


def write_records(repo: Path, records: Records) -> None:
    path = repo / RECORDS
    if records or path.exists():
        path.write_text(json.dumps(records, indent=2, sort_keys=True) + "\n", encoding="utf-8")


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
    # Platform key -> a file that changed after its last test run.
    old_runs: Dict[str, str] = field(default_factory=dict)
    # Platform key -> scenarios whose text changed after their test was checked.
    reworded: Dict[str, List[str]] = field(default_factory=dict)
    records: Records = field(default_factory=dict)
    # What --confirm asked for and could not be recorded.
    unconfirmed: List[str] = field(default_factory=list)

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
    active = {platform.key for platform in platforms}
    known = set(PLATFORMS) | active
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
        if not scenario.platforms & active:
            raise TraceError(
                "%s applies to no platform of this app: %s"
                % (scenario.id, ", ".join(sorted(scenario.platforms)))
            )


def check_confirmed(
    confirmed: Set[Tuple[str, str]], scenarios: Iterable[str], platforms: List[Platform]
) -> None:
    keys = {platform.key for platform in platforms}
    for key, scenario_id in sorted(confirmed):
        if key not in keys:
            raise TraceError("--confirm: %s is not a platform of this app" % key)
        if scenario_id not in scenarios:
            raise TraceError("--confirm: %s is not in the spec" % scenario_id)


def build_matrix(repo: Path, confirmed: Iterable[Tuple[str, str]] = ()) -> Matrix:
    """The state of every scenario on every platform.

    confirmed holds the (platform key, scenario ID) pairs whose test was just checked
    against the text the spec has now.
    """
    confirmed = set(confirmed)
    platforms = active_platforms(load_config(repo))
    scenarios = parse_scenarios(repo)
    if not scenarios:
        raise TraceError("no scenarios found in spec/features")
    check_restrictions(scenarios, platforms)
    known = {scenario.id: scenario for scenario in scenarios}
    check_confirmed(confirmed, known, platforms)
    earlier = read_records(repo)
    matrix = Matrix(platforms=platforms, rows=[(scenario, {}) for scenario in scenarios], orphans={})
    for platform in platforms:
        key = platform.key
        results = read_results(repo, platform)
        old_run = changed_since_the_run(repo, platform)
        tests_of: Dict[str, List[str]] = {}
        matrix.orphans[key] = []
        for name, scenario_id in sorted(find_tests(repo, platform).items()):
            scenario = known.get(scenario_id) if scenario_id else None
            if scenario is None or not applies(scenario, key):
                matrix.orphans[key].append(name)
            else:
                tests_of.setdefault(scenario.id, []).append(name)
        for scenario, cells in matrix.rows:
            status = cell_status(scenario, key, tests_of.get(scenario.id, []), results)
            record = earlier.get(scenario.id, {}).get(key)
            if (key, scenario.id) in confirmed:
                if status == PASS:
                    record = scenario.digest
                else:
                    matrix.unconfirmed.append(
                        "%s on %s was not confirmed: %s" % (scenario.id, key, status)
                    )
            reworded = status == PASS and record is not None and record != scenario.digest
            if reworded:
                matrix.reworded.setdefault(key, []).append(scenario.id)
            if old_run and status in (PASS, FAIL):
                matrix.old_runs[key] = old_run
                status = OUTDATED
            elif reworded:
                status = OUTDATED
            if status == PASS and record is None:
                # A new test was written for the text the spec has now.
                record = scenario.digest
            if record is not None and status not in (MISSING, NOT_APPLICABLE):
                matrix.records.setdefault(scenario.id, {})[key] = record
            cells[key] = status
    return matrix


LABELS = {
    "en": {
        "title": "Traceability",
        "scenario": "Scenario",
        PASS: "pass",
        FAIL: "fail",
        MISSING: "missing",
        NOT_RUN: "not run",
        NOT_APPLICABLE: "not applicable",
        OUTDATED: "outdated",
        "outdated_title": "Outdated",
        "old_run": "the last test run is older than `%s`",
        "reworded": "the text of %s changed after its test was written",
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
        OUTDATED: "superato",
        "outdated_title": "Superati",
        "old_run": "l'ultima esecuzione dei test è precedente a `%s`",
        "reworded": "il testo di %s è cambiato dopo la scrittura del test",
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
    if matrix.old_runs or matrix.reworded:
        lines += ["", "## " + labels["outdated_title"]]
        for platform in matrix.platforms:
            if platform.key in matrix.old_runs:
                reason = labels["old_run"] % matrix.old_runs[platform.key]
                lines.append("- %s: %s" % (platform.label, reason))
            for scenario_id in matrix.reworded.get(platform.key, []):
                lines.append("- %s: %s" % (platform.label, labels["reworded"] % scenario_id))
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
    parser.add_argument(
        "--confirm",
        nargs="+",
        action="append",
        default=[],
        metavar=("PLATFORM", "SC-nnn"),
        help="record that the tests of these scenarios were checked against the text the"
        " spec has now; may be repeated for other platforms",
    )
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    output = repo / "trace" / "report.md"
    try:
        if any(len(names) < 2 for names in args.confirm):
            raise TraceError("--confirm needs a platform and at least one scenario ID")
        confirmed = [(names[0], scenario_id) for names in args.confirm for scenario_id in names[1:]]
        matrix = build_matrix(repo, confirmed)
        report = render(matrix, str(load_config(repo).get("spec_language", "en")))
        output.parent.mkdir(exist_ok=True)
        output.write_text(report, encoding="utf-8")
        write_records(repo, matrix.records)
    except (TraceError, OSError) as error:
        discard_report(output)
        print("traceability: %s" % error, file=sys.stderr)
        return 2
    print(report)
    for problem in matrix.unconfirmed:
        print("traceability: %s" % problem, file=sys.stderr)
    return 0 if matrix.ok else 1


if __name__ == "__main__":
    sys.exit(main())
