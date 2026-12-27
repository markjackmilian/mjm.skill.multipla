"""Acceptance tests: one per scenario of the spec, through the command line."""

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from typing import List

APP = Path(__file__).resolve().parent.parent / "plants.py"


class AcceptanceTest(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = folder.name

    def run_app(self, *arguments: str) -> List[str]:
        """Run the app as a person would and return the lines it shows."""
        done = subprocess.run(
            [sys.executable, str(APP), *arguments],
            env=dict(os.environ, PLANTS_HOME=self.home),
            capture_output=True,
            text=True,
            timeout=30,
        )
        return done.stdout.splitlines()

    def elements(self, lines: List[str], identifier: str) -> List[str]:
        """The text of every element with this identifier, in the order shown."""
        prefix = "[%s]" % identifier
        return [line[len(prefix):].strip() for line in lines if line.startswith(prefix)]

    def test_SC001_the_app_launches(self) -> None:
        screen = self.run_app()
        self.assertEqual(len(self.elements(screen, "app.root")), 1)

    def test_SC002_empty_list(self) -> None:
        screen = self.run_app("list")
        self.assertEqual(len(self.elements(screen, "plants.empty")), 1)

    def test_SC003_add_a_plant(self) -> None:
        self.run_app("add", "Basil")
        screen = self.run_app("list")
        self.assertEqual(len(self.elements(screen, "plants.list")), 1)
        self.assertEqual(self.elements(screen, "plants.item"), ["Basil"])

    def test_SC004_an_empty_name_is_refused(self) -> None:
        refused = self.run_app("add", "")
        self.assertEqual(len(self.elements(refused, "plants.error")), 1)
        screen = self.run_app("list")
        self.assertEqual(len(self.elements(screen, "plants.empty")), 1)
