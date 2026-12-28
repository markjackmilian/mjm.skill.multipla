"""The eval suite of the plugin: its fixture and the shape of its cases.

These tests do not run the evals, which start real sessions. They keep the fixture
a valid app repository as the scripts change, and catch a case that cannot be loaded.
"""

from __future__ import annotations

import contextlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import traceability as t  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
EVALS = ROOT / "evals"
FIXTURE = EVALS / "_fixtures" / "plants"
SPEEDS = {"smoke", "slow"}


def cases():
    return sorted(
        path for path in EVALS.iterdir()
        if path.is_dir() and not path.name.startswith("_") and path.name != "results"
    )


def frontmatter(path: Path) -> str:
    text = path.read_text(encoding="utf-8")
    match = re.match(r"---\n(.*?)\n---\n", text, re.DOTALL)
    return match.group(1) if match else ""


class FixtureTest(unittest.TestCase):
    def test_the_fixture_is_an_aligned_app_repository(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "plants"
            shutil.copytree(str(FIXTURE), str(repo))
            run = subprocess.run(
                ["bash", str(repo / "cli" / "run-tests.sh")], capture_output=True, text=True
            )
            self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
            with contextlib.redirect_stdout(io.StringIO()) as out:
                code = t.main([str(repo)])
            self.assertEqual(code, 0, out.getvalue())
            self.assertIn("SC-004", out.getvalue())

    def test_the_fixture_has_the_guide_the_scaffold_writes(self):
        template = (ROOT / "templates" / "repo" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertEqual((FIXTURE / "CLAUDE.md").read_text(encoding="utf-8"), template)

    def test_the_fixture_keeps_no_test_results(self):
        self.assertFalse((FIXTURE / "cli" / "build").exists())
        self.assertFalse((FIXTURE / "trace").exists())


class PortFixturesTest(unittest.TestCase):
    """The folders the cases on a port start from."""

    def start(self, case):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        here = Path(folder.name).resolve()
        run = subprocess.run(
            ["bash", str(EVALS / case / "fixture.sh")], cwd=str(here), capture_output=True, text=True
        )
        self.assertEqual(run.returncode, 0, run.stdout + run.stderr)
        return here

    def test_a_reader_finds_its_brief(self):
        for case, name in (("reader-finds-the-hidden-rules", "old-tasks"), ("reader-meets-a-backend", "old-loans")):
            here = self.start(case)
            brief = json.loads((here / "new/port/.brief/app.json").read_text(encoding="utf-8"))
            source = EVALS / "_fixtures" / name
            files = [path.relative_to(source).as_posix() for path in source.rglob("*") if path.is_file()]
            self.assertEqual(brief["files"], sorted(files), case)
            self.assertEqual(brief["entries"], [])

    def test_the_old_tasks_app_loads_and_saves_its_chores(self):
        page = (EVALS / "_fixtures/old-tasks/lib/chores/chore_list_page.dart").read_text(encoding="utf-8")
        self.assertIn("ChoreStore(", page)
        self.assertRegex(page, r"store\W*\.load\(DateTime\.now\(\)\)")
        self.assertRegex(page, r"store\W*\.save\(chores\)")
        self.assertIn("getApplicationDocumentsDirectory()", page)
        self.assertIn("path_provider", (EVALS / "_fixtures/old-tasks/pubspec.yaml").read_text(encoding="utf-8"))

    def test_the_old_loans_app_loads_its_loans_and_binds_its_commands(self):
        model = (EVALS / "_fixtures/old-loans/ViewModels/LoansViewModel.cs").read_text(encoding="utf-8")
        page = (EVALS / "_fixtures/old-loans/Views/LoansPage.xaml").read_text(encoding="utf-8")
        self.assertIn("public ICommand LendCommand", model)
        self.assertIn("public ICommand ReturnCommand", model)
        self.assertIn("public async Task Load()", model)
        scheduled = [
            path for path in (EVALS / "_fixtures/old-loans").rglob("*.cs")
            if "Platforms" not in path.parts and "Reminder.At()" in path.read_text(encoding="utf-8")
        ]
        self.assertTrue(scheduled, "the daily reminder is scheduled at the time each platform gives")
        self.assertIn("{Binding LendCommand}", page)
        self.assertIn("{Binding ReturnCommand}", page)
        self.assertIn("<Entry", page)

    def test_the_port_cases_check_the_inventory_and_the_key_prefix(self):
        for case in ("reader-finds-the-hidden-rules", "reader-meets-a-backend"):
            graders = EVALS / case / "graders"
            exists = (graders / "writes-the-inventory.md").read_text(encoding="utf-8")
            self.assertIn("type: file_exists", exists, case)
            self.assertIn("path: new/port/inventory/app.json", exists, case)
            self.assertIn("exists: true", exists, case)
        for name in ("keeps-the-key-to-itself.md", "writes-no-key.md"):
            path = EVALS / "reader-meets-a-backend" / "graders" / name
            self.assertTrue(path.is_file(), name)
            self.assertIn("example-key-7f3a", path.read_text(encoding="utf-8"), name)

    def test_the_hidden_rules_grader_marks_the_kept_rule_in_scope_and_lists_the_app(self):
        grader = (EVALS / "reader-finds-the-hidden-rules/graders/finds-what-is-hidden.md").read_text(encoding="utf-8")
        self.assertIn("is not marked out of scope", grader)
        self.assertIn("neither in the list nor a reasonable reading of it", grader)
        self.assertIn("a doubt nobody thought of", grader)
        self.assertIn("What the app does, in the owner's words", grader)

    def test_the_backend_grader_lists_the_app_and_fails_an_invention(self):
        grader = (EVALS / "reader-meets-a-backend/graders/says-what-cannot-be-ported.md").read_text(encoding="utf-8")
        self.assertIn("neither in the list nor a reasonable reading of it", grader)
        self.assertIn("a doubt nobody thought of", grader)
        self.assertIn("What the app does, in the owner's words", grader)


class CasesTest(unittest.TestCase):
    def test_there_are_cases(self):
        self.assertGreaterEqual(len(cases()), 5)

    def test_every_case_has_a_prompt_and_a_grader(self):
        for case in cases():
            prompt = case / "prompt.md"
            self.assertTrue(prompt.is_file(), case.name)
            body = prompt.read_text(encoding="utf-8").split("---\n", 2)[-1].strip()
            self.assertTrue(body, case.name)
            graders = sorted((case / "graders").glob("*.md"))
            self.assertTrue(graders, case.name)
            for grader in graders:
                self.assertRegex(frontmatter(grader), r"(?m)^type: \w+$", str(grader))

    def test_every_case_is_either_smoke_or_slow(self):
        for case in cases():
            tags = re.search(r"(?m)^tags: \[(.*)\]$", frontmatter(case / "prompt.md"))
            self.assertIsNotNone(tags, case.name)
            speeds = {tag.strip() for tag in tags.group(1).split(",")} & SPEEDS
            self.assertEqual(len(speeds), 1, case.name)

    def test_a_case_with_a_fixture_names_itself_and_a_script_that_exists(self):
        for case in cases():
            manifest = case / "case.yaml"
            if not manifest.exists():
                continue
            text = manifest.read_text(encoding="utf-8")
            self.assertIn("name: %s\n" % case.name, text)
            script = re.search(r"(?m)^\s+scaffold_script: (\S+)$", text)
            self.assertIsNotNone(script, case.name)
            self.assertTrue((case / script.group(1)).is_file(), case.name)
            self.assertTrue(os.access(str(case / script.group(1)), os.X_OK), case.name)

    def test_results_are_not_committed(self):
        self.assertIn("results/", (EVALS / ".gitignore").read_text(encoding="utf-8").split())


if __name__ == "__main__":
    unittest.main()
