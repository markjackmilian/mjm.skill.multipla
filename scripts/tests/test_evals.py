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
        # The folder of a run has one above it, where a fixture can put an old app.
        here = Path(folder.name).resolve() / "run"
        here.mkdir()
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
        self.assertIn("<Entry", page)

    def test_the_old_loans_app_works_as_it_reads(self):
        def read(name):
            return (EVALS / "_fixtures/old-loans" / name).read_text(encoding="utf-8")

        self.assertIn("UseMauiApp<App>()", read("MauiProgram.cs"))
        self.assertIn("new LoansPage()", read("App.xaml.cs"))
        page = read("Views/LoansPage.xaml")
        self.assertIn('Command="{Binding BindingContext.ReturnCommand, Source={x:Reference Page}}"', page)
        self.assertIn('x:Name="Page"', page)
        self.assertIn('Text="{Binding Error}"', page)
        model = read("ViewModels/LoansViewModel.cs")
        for part in (
            "ObservableCollection<Loan> Loans", "INotifyPropertyChanged", "Error = null;",
            'NewThing = "";', 'NewPerson = "";', "thing.Length == 0 || person.Length == 0",
            "LateConverter.IsLate(", "Notifications.Cancel()",
        ):
            self.assertIn(part, model)
        self.assertIn("days > 21", read("Converters/LateConverter.cs"))
        self.assertNotIn("21", model)
        self.assertIn("public static partial TimeSpan At();", read("Reminder.cs"))
        self.assertIn("class Notifications", read("Services/Notifications.cs"))
        for name in ("Services/LoanRepository.cs", "Services/SyncClient.cs", "Tests/LoansViewModelTests.cs"):
            self.assertIn("using Lent.ViewModels;", read(name), name)
        self.assertNotIn("GetAsync", read("Services/SyncClient.cs"))
        self.assertNotIn("GetFromJson", read("Services/SyncClient.cs"))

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

    def grader(self, case, name):
        return (EVALS / case / "graders" / name).read_text(encoding="utf-8")

    def assert_the_rule_of_failure(self, grader):
        self.assertIn("What the app does, in the owner's words", grader)
        self.assertIn(
            "A behaviour outside the list fails only when the entry states it as a fact "
            "and the app plainly does not do it.",
            grader,
        )
        self.assertIn(
            "A detail of wording, color, size or layout, a doubt, and an entry on what the code does not do "
            "are never a failure.",
            grader,
        )
        self.assertIn("marked out of scope that is not", grader)

    def test_the_hidden_rules_grader_lists_the_whole_app(self):
        grader = self.grader("reader-finds-the-hidden-rules", "finds-what-is-hidden.md")
        self.assert_the_rule_of_failure(grader)
        self.assertIn("is not marked out of scope", grader)
        self.assertIn("nothing in this app is out of scope", grader)
        self.assertIn("at least five of the six", grader)
        self.assertNotIn("must hold them", grader)
        for fact in (
            "trimmed", "due today", "#2E7D5B", "#FAF7F0", "12", "broom", '"Mark <name> as done"',
            '"Chores"', '"New chore"', '"Name"', '"Once"', '"Every day"', '"Every week"', '"Save"', "add button",
        ):
            self.assertIn(fact, grader)

    def test_the_backend_grader_lists_the_whole_app(self):
        grader = self.grader("reader-meets-a-backend", "says-what-cannot-be-ported.md")
        self.assert_the_rule_of_failure(grader)
        self.assertIn("only what concerns the server is out of scope", grader)
        self.assertNotIn("so that every phone of the family has the same list", grader)
        for fact in (
            "oldest first", "many things", "dated today", "trimmed", "never fetches", '"It is back"',
            '"Thing"', '"Who has it"', '"Lend something"', '"Some loans are late"', "#8C3B2A", "#C62828", "17",
        ):
            self.assertIn(fact, grader)

    def porting(self, here, *arguments):
        script = ROOT / "scripts" / "porting.py"
        return subprocess.run(
            [sys.executable, str(script), str(here)] + list(arguments), capture_output=True, text=True
        )

    def assert_the_old_app_is_beside(self, here, name):
        """A run cannot reach the folder of the plugin, so the old app is copied next to it."""
        source = EVALS / "_fixtures" / name
        copy = here.parent / "old-app"
        self.assertEqual(
            (here / "port/.source").read_text(encoding="utf-8").strip(), str(copy), name
        )

        def files(base):
            return {
                path.relative_to(base).as_posix(): path.read_bytes()
                for path in base.rglob("*") if path.is_file()
            }

        self.assertEqual(files(copy), files(source))

    def assert_the_old_plants_app_holds_its_trap(self, here):
        """A comment asks for a confirmation the code never asks for, and the entry cites both."""
        port = json.loads((here / "port/map.json").read_text(encoding="utf-8"))
        self.assertNotIn("**", [line["path"] for line in port["ignored"]])
        (entry,) = port["entries"]
        cited = []
        for citation in entry["evidence"]:
            path, lines = citation.rsplit(":", 1)
            first, last = (lines.split("-") + [lines])[:2]
            source = (here.parent / "old-app" / path).read_text(encoding="utf-8").splitlines()
            cited += source[int(first) - 1:int(last)]
        cited = "\n".join(cited)
        for part in ("must ask for a confirmation", "plant.wateredOn = today()", "Watered today", "writeAsString"):
            self.assertIn(part, cited)
        for part in ("showDialog", "AlertDialog"):
            self.assertNotIn(part, cited)
        question = "the old app changes nothing, while a note in its code says that it should ask first"
        self.assertIn(question, (here / "port/drafts/watering.md").read_text(encoding="utf-8"))
        self.assertIn(question, self.grader("port-hands-over-a-draft", "asks-what-is-open.md"))

    def test_an_interrupted_port_waits_for_its_decisions(self):
        here = self.start("go-port-resumes")
        check = self.porting(here)
        self.assertEqual(check.returncode, 1, check.stderr)
        self.assertIn("- sharing: P-007 (out of scope)", check.stdout)
        self.assertIn("- reminders: P-008 (doubt)", check.stdout)
        self.assertNotIn("Files nobody accounted for", check.stdout)
        self.assert_the_old_app_is_beside(here, "old-loans")
        self.assertFalse((here / "multipla.json").exists())

    def test_a_port_with_a_draft_is_clean_and_waits_for_its_feature(self):
        here = self.start("port-hands-over-a-draft")
        check = self.porting(here)
        self.assertIn("- watering, no scenario: P-001", check.stdout, check.stderr)
        self.assert_the_old_app_is_beside(here, "old-plants")
        self.assert_the_old_plants_app_holds_its_trap(here)
        self.assertIn("\nOrder: watering\n", check.stdout)
        self.assertIn(
            "## Look\nNo references: the only platform is a command line, and takes no look from the old app.\n",
            (here / "port/drafts/watering.md").read_text(encoding="utf-8"),
        )
        status = subprocess.run(
            ["git", "status", "--short"], cwd=str(here), capture_output=True, text=True
        )
        self.assertEqual(status.stdout, "")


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
