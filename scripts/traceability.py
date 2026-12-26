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
