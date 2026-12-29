from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import platforms as p  # noqa: E402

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
    REPORT_HEADINGS = {
        "ios-swift": "## iOS report",
        "android-kotlin": "## Android report",
        "platform": "## <platform key> report",
    }

    def agent(self, name):
        return (ROOT / "agents" / (name + ".md")).read_text(encoding="utf-8")

    def test_frontmatter(self):
        for name in self.REPORT_HEADINGS:
            fields = frontmatter(ROOT / "agents" / (name + ".md"))
            self.assertEqual(fields["name"], name)
            self.assertTrue(fields["description"], name)
            self.assertEqual(fields["tools"], "Read, Write, Edit, Glob, Grep, Bash, Skill")
            for key in IGNORED_IN_PLUGIN_AGENTS:
                self.assertNotIn(key, fields, name)

    def test_each_agent_is_told_to_stay_out_of_the_other_platform(self):
        for name, forbidden in self.AGENTS.items():
            text = (ROOT / "agents" / (name + ".md")).read_text(encoding="utf-8")
            self.assertIn("Never open `%s`" % forbidden, text, name)

    def test_the_general_agent_stays_out_of_every_other_platform(self):
        text = self.agent("platform")
        self.assertIn("Read only `multipla.json`, `spec/**` and your own folder.", text)
        self.assertIn("Write only inside your own folder.", text)
        self.assertIn("Never open the folder of another platform", text)
        self.assertIn("Never edit `spec/`, `trace/` or `multipla.json`.", text)

    def test_every_agent_installs_nothing_and_stops_only_what_it_started(self):
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            self.assertIn("Install nothing on the machine.", text, name)
            self.assertIn("Stop only what you started.", text, name)
            self.assertIn("Never edit `spec/`, `trace/` or `multipla.json`.", text, name)

    def test_the_android_agent_leaves_the_shared_daemons_alone(self):
        text = self.agent("android-kotlin")
        self.assertIn("`./gradlew --stop`", text)
        self.assertIn("`adb kill-server`", text)

    def test_every_agent_writes_down_what_the_next_run_must_know(self):
        for name in self.REPORT_HEADINGS:
            self.assertIn("When you settled something the next run must know", self.agent(name), name)

    def test_the_general_agent_builds_to_the_contract(self):
        text = self.agent("platform")
        for field in p.CONTRACT_FIELDS:
            self.assertIn("- `%s`:" % field, text, field)
        self.assertIn("Build the project to the contract, not the contract to the project.", text)
        self.assertIn("`Bootstrap: yes`", text)

    def skills_section(self, name):
        match = re.search(r"^## Skills\n(.*?)(?=^## |\Z)", self.agent(name), re.S | re.M)
        self.assertTrue(match, "%s has no Skills section" % name)
        return match.group(1).strip()

    def test_every_agent_works_with_the_skills_the_owner_chose(self):
        sections = [self.skills_section(name) for name in self.REPORT_HEADINGS]
        self.assertEqual(sections[0], sections[1])
        self.assertEqual(sections[0], sections[2])
        for name in self.REPORT_HEADINGS:
            self.assertIn("- `Skills`:", self.agent(name), name)

    def test_a_skill_shapes_the_work_and_never_the_rules(self):
        section = self.skills_section("platform")
        self.assertIn("Invoke each one with the Skill tool", section)
        self.assertIn("Use no skill the brief does not list", section)
        self.assertIn("The work cycle of this file still holds in full", section)
        self.assertIn("do not do it, and say under `Notes` what you left out", section)
        self.assertIn("on a line that starts with `skill:`", section)

    def test_an_agent_reports_what_it_decided_where_the_spec_is_silent(self):
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            self.assertIn("on a line that starts with `choice:`", text, name)
            self.assertIn("  - choice: <", text, name)

    def test_a_labelled_note_is_written_only_when_there_is_one(self):
        for name in self.REPORT_HEADINGS:
            self.assertIn(
                "only when there is one to report: the orchestrator acts on each of them",
                self.agent(name),
                name,
            )

    def test_the_bootstrap_leaves_the_brand_for_the_first_feature(self):
        self.assertIn("Leave the brand for the first feature", self.agent("platform"))

    def test_every_agent_is_told_its_platform_in_the_brief(self):
        for name in self.REPORT_HEADINGS:
            self.assertIn("- `Platform`:", self.agent(name), name)

    def look_section(self, name):
        match = re.search(r"^## The look\n(.*?)(?=^## |\Z)", self.agent(name), re.S | re.M)
        self.assertTrue(match, "%s has no section on the look" % name)
        return match.group(1).strip()

    def test_every_agent_follows_a_reference_in_the_same_way(self):
        sections = [self.look_section(name) for name in self.REPORT_HEADINGS]
        self.assertEqual(sections[0], sections[1])
        self.assertEqual(sections[0], sections[2])
        section = sections[0]
        self.assertIn("**The reference wins** over the interface guidelines", section)
        self.assertIn("**The platform wins** only for", section)
        accessibility = (
            "accessibility: larger text, what a screen reader needs, contrast, "
            "a touch area enlarged up to the minimum the system asks for"
        )
        self.assertIn("for " + accessibility, section)
        self.assertIn(accessibility, self.agent(p.REVIEWER_AGENT))
        self.assertIn(
            "for the system font of the platform, where the reference shows the system font "
            "of the platform it was made on", section)
        self.assertIn("Never open a picture with the key of another platform in its name", section)
        self.assertIn("compare them yourself, element by element", section)
        self.assertIn("on a line that starts with `look:`", section)
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            self.assertIn("- `Look` (optional):", text, name)
            self.assertIn("  - look: <reference>:", text, name)
            self.assertIn("A scenario with a `Reference:` line", text, name)
            self.assertIn("no `Look` and no `Brand: changed`, stop", text, name)

    def test_the_look_is_a_reason_to_change_code_that_passes(self):
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            self.assertIn(
                "The exception is the look: when the scenario has a reference and the capture "
                "differs from it, correct the app code even though the test passes.", text, name)
            self.assertIn(
                "With `Look`, correct the differences it lists, even though no test fails; when the "
                "brief names nothing else, skip step 3 and write `none` under `Scenarios`.", text, name)

    def test_every_agent_deletes_only_the_tests_it_was_told_to(self):
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            cycle = text[text.index("## Work cycle"):text.index("## Tests")]
            self.assertIn(
                "Delete only a test named in `Removed`. When your change removes something the test of "
                "another scenario looks for, keep in the app every identifier the spec names, on the "
                "element that takes its place, and leave that test alone. Update how a test finds "
                "something only where the spec does not name it, and keep what it checks. When that "
                "scenario can no longer hold, record a spec question and leave its test in place.",
                cycle, name)

    def test_the_status_bar_no_capture_shows_must_be_readable(self):
        for name in self.REPORT_HEADINGS:
            section = self.look_section(name)
            self.assertIn(
                "A capture leaves out what the system draws over the app, so nobody checks it there.",
                section, name)
            self.assertIn(
                "Where there is a status bar, the app still chooses whether its text and icons are "
                "light or dark: make them readable on what is behind them, on every screen and in "
                "both modes. Before changing its colors, look at it on the running app, with a "
                "screenshot of the device, and change it only when it cannot be read.", section, name)
        text = self.agent("android-kotlin")
        code = text[text.index("## App code"):text.index("## The look")]
        for word in ("`enableEdgeToEdge`", "`SystemBarStyle.dark(...)`", "`isAppearanceLightStatusBars = false`",
                     "follows the mode of the device, not the color of the header"):
            self.assertIn(word, code)

    def test_the_ios_app_keeps_its_swiftui_start(self):
        text = self.agent("ios-swift")
        code = text[text.index("## App code"):text.index("## The look")]
        self.assertIn("The app starts from a SwiftUI `App` with a `WindowGroup`.", code)
        self.assertIn(
            "Never replace it with an app delegate or a hosting controller of your own to style "
            "something: a look that cannot be reached without that is a `look:` note.", code)

    def test_every_agent_sees_the_app_start_before_the_whole_suite(self):
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            cycle = text[text.index("## Work cycle"):text.index("## Tests")]
            launch = (
                "When your change touches how the app starts, first launch the app once and see "
                "that it stays open.")
            self.assertIn(launch + " Run `./run-tests.sh` again.", cycle, name)
            self.assertIn(
                "When every test fails in the same way, suspect the launch: read the log or the "
                "crash report first.", cycle, name)

    def test_every_agent_opens_each_capture_it_corrected(self):
        for name in self.REPORT_HEADINGS:
            self.assertIn(
                "run the tests again to renew the captures, then open the capture of each reference "
                "it names, not only one.", self.look_section(name), name)

    def test_the_text_sizes_of_a_reference_still_grow(self):
        for name in self.REPORT_HEADINGS:
            self.assertIn(
                "The text sizes of a reference are those at the default text size of the system: "
                "they still grow when the user asks for larger text.", self.look_section(name), name)
        text = self.agent("ios-swift")
        code = text[text.index("## App code"):text.index("## The look")]
        self.assertIn("`@ScaledMetric`", code)
        self.assertIn("`Font.custom(_:size:relativeTo:)`", code)

    def test_every_agent_finds_the_reference_line_in_both_spec_languages(self):
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            self.assertIn(
                "A scenario with a line `- Reference: <screen>.<state>.<light or dark>` "
                "(`- Riferimento: ...` when the spec is in Italian)", self.look_section(name), name)
            self.assertIn(
                "A scenario with a `Reference:` line (`Riferimento:` when the spec is in Italian)",
                text, name)

    def test_the_stop_sentence_separates_its_cases(self):
        for name in self.REPORT_HEADINGS:
            self.assertIn(", no `Look` and no `Brand: changed`, stop", self.agent(name), name)

    def test_a_pack_agent_captures_before_the_mode_is_restored(self):
        for name in ("ios-swift", "android-kotlin"):
            text = self.agent(name)
            self.assertIn("as the last step inside it: `inMode` restores light mode when it ends", text, name)
            self.assertIn("have `run-tests.sh` empty and create `build/captures/` before the run", text, name)

    def test_the_general_agent_keeps_captures_out_of_git(self):
        self.assertIn(
            "keeps build output, outcomes, logs and captures out of git", self.agent("platform"))

    def test_the_general_agent_knows_the_captures_field(self):
        self.assertIn("- `captures` (only when", self.agent("platform"))

    def code_section(self, name):
        text = self.agent(name)
        return text[text.index("## App code"):text.index("## The look")]

    def test_the_way_back_of_the_system_works_on_every_screen(self):
        """A hand-made navigation passes every scenario and every review of the look."""
        for name in self.REPORT_HEADINGS:
            self.assertIn(
                "Move from one screen to the next with the platform's own navigation, never with layers "
                "of your own, also where a reference gives the screens a bar of its own. Before you report, "
                "try the system way back, where there is one, on the running app, from every screen you added or changed.",
                self.code_section(name), name)
        self.assertIn("can switch off the swipe from the left edge", self.code_section("ios-swift"))

    def test_a_confirmation_is_the_one_of_the_platform(self):
        for name in self.REPORT_HEADINGS:
            self.assertIn(
                "A confirmation or a message that interrupts the user is the platform's own alert, not one you draw.",
                self.code_section(name), name)
            self.assertIn("standard alerts and confirmations, share sheets and system pickers", self.look_section(name))

    def test_an_alert_of_the_system_is_found_without_an_identifier(self):
        """On an iPhone an identifier on a button of the alert makes two of it."""
        self.assertIn("find it through `app.alerts` and its buttons by the text the spec gives, and put no identifier "
                      "on them.", self.agent("ios-swift"))
        text = self.agent("platform")
        self.assertIn("The one exception is an alert the system draws and gives no identifier to", text)
        self.assertIn("In a terminal it is a question in the terminal.", text)

    def test_the_ios_agent_can_try_the_swipe(self):
        code = self.code_section("ios-swift")
        self.assertIn("Try the swipe with a temporary UI test that drags from the left edge", code)
        self.assertIn("delete it before the last whole run. When a scenario already does the swipe, that is enough.", code)

    def test_a_restart_keeps_the_language_and_the_day(self):
        self.assertIn("launch again without `-resetState`, keeping the other arguments.", self.agent("ios-swift"))

    def test_a_difference_the_words_name_is_settled(self):
        self.assertIn("A difference the layout itself names is settled: list it under `Allowed`.",
                      self.agent(p.REVIEWER_AGENT))

    def test_the_output_of_a_command_stays_in_the_folder(self):
        for name in self.REPORT_HEADINGS:
            self.assertIn(
                "never to `/tmp`, where every run on the machine would write over it.", self.agent(name), name)

    def test_every_agent_looks_for_an_icon_in_the_brand_first(self):
        section = self.look_section("platform")
        self.assertIn("copy the ones you need into your folder, before you think of an icon of the system.", section)
        self.assertIn("no words say which one an element shows, that is a spec question.", section)
        self.assertIn("The file the spec names as the icon of the app becomes its icon", section)

    def test_a_test_does_not_compute_the_text_it_expects(self):
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            tests = text[text.index("## Tests"):text.index("## App code")]
            self.assertIn("Write the text a test expects by hand, as the scenario gives it.", tests, name)
            self.assertIn("the test hands them to the app when it starts it", tests, name)
            self.assertIn("A screen that shows one of them where the spec does not say so is a spec question.", tests, name)

    def test_the_whole_suite_runs_once_before_the_report(self):
        """An iPhone suite of 120 tests took 47 minutes, and ran whole for every correction."""
        for name in self.REPORT_HEADINGS:
            text = self.agent(name)
            cycle = text[text.index("## Work cycle"):text.index("## Tests")]
            self.assertIn(
                "While you work, run only the tests you are working on: `./run-tests.sh SC-014 SC-015`. When the "
                "script of this project takes no IDs, run it whole. Before you report, run it once without IDs: "
                "a run replaces the outcomes and the captures of the one before, so after a run of a few tests "
                "all the others count as not run.", cycle, name)

    def test_a_capture_is_the_same_on_another_day(self):
        self.assertIn(
            "A capture must come out the same on another day: no date of today in it, and no scroll bar, cursor or "
            "other thing that comes and goes.", self.look_section("platform"))

    def test_the_reviewer_measures_nothing_exactly(self):
        text = self.agent(p.REVIEWER_AGENT)
        self.assertIn("Place each element from the top of the app's own content", text)
        self.assertIn('A size or a color you read from a picture is an estimate: write it with "about".', text)

    def test_the_reviewer_reads_pictures_and_the_spec_and_changes_nothing(self):
        fields = frontmatter(ROOT / "agents" / (p.REVIEWER_AGENT + ".md"))
        self.assertEqual(fields["name"], p.REVIEWER_AGENT)
        self.assertEqual(fields["tools"], "Read, Glob")
        text = self.agent(p.REVIEWER_AGENT)
        self.assertIn("no code, no picture of another platform, no other capture", text)
        self.assertIn("Everything else is a defect", text)
        self.assertIn("Never invent a difference", text)
        self.assertIn("The user does.", text)
        for label in ["`Picture`", "`Capture`", "`Layout`", "- Verdict:", "- Defects:", "- Allowed:"]:
            self.assertIn(label, text, label)

    def test_the_reviewer_allows_only_what_the_design_allows(self):
        text = self.agent(p.REVIEWER_AGENT)
        for kind in [
            "what the system draws: permission requests, the keyboard, the status bar,"
            " the bar or line for system gestures, standard alerts and confirmations, share sheets, system pickers;",
            "the system way back;",
            "safe areas, and what a screen of another size shows more or less of;",
            "accessibility: larger text, what a screen reader needs, contrast,"
            " a touch area enlarged up to the minimum the system asks for;",
            "the system font of the platform, where the reference shows the system font"
            " of the platform it was made on.",
        ]:
            self.assertIn(kind, text, kind)
        section = text[text.index("## Allowed differences"):text.index("Everything else is a defect")]
        self.assertEqual(len(re.findall(r"^- ", section, re.M)), 5)

    def test_the_reviewer_reads_a_layout_for_one_state_and_mode(self):
        text = self.agent(p.REVIEWER_AGENT)
        self.assertIn("every sentence of the layout that applies to the state and the mode of this reference", text)
        self.assertIn("A layout file describes the whole screen.", text)

    def test_the_reviewer_looks_again_at_weights_and_corners(self):
        text = self.agent(p.REVIEWER_AGENT)
        section = text[text.index("## How to compare"):text.index("## Allowed differences")]
        self.assertIn("go through both pictures a second time, element by element", section)
        self.assertIn(
            "for every text, whether its strokes are thicker or thinner than in the reference, "
            "compared with the other texts of the same picture;", section)
        self.assertIn("for every box, button and label, whether its corners are as round as in the reference.", section)

    def test_the_reviewer_does_not_choose_between_picture_and_layout(self):
        text = self.agent(p.REVIEWER_AGENT)
        self.assertIn("When the picture and the layout disagree, do not choose.", text)
        self.assertIn("- Unclear:\n  - <element>: <what the picture shows> / <what the layout says>", text)

    def test_a_difference_the_reviewer_is_not_sure_of_is_no_defect(self):
        text = self.agent(p.REVIEWER_AGENT)
        self.assertIn(
            "`Defects` holds only what you are sure of: a difference you are not sure of goes under "
            "`Unclear`, with what makes you unsure, and never makes the verdict \"defects\" by itself.", text)
        self.assertNotIn("say so in that line", text)
        report = text[text.index("- Unclear:"):]
        self.assertIn("  - <element>: <a difference you are not sure of, and what makes you unsure>\n", report)

    def test_the_reviewer_says_when_it_could_not_compare(self):
        text = self.agent(p.REVIEWER_AGENT)
        self.assertIn("is missing or cannot be read", text)
        self.assertIn("Never guess what a file you could not open shows.", text)
        self.assertIn(
            '- Verdict: <"same", "only allowed differences", "defects" or "not compared">', text)

    def test_the_report_of_the_reviewer_ends_with_its_structure(self):
        text = self.agent(p.REVIEWER_AGENT)
        self.assertLess(text.index("- Allowed:"), text.index("- Unclear:"))
        self.assertIn("Write `none` under `Defects`, `Allowed` and `Unclear`", text)
        self.assertIn("Write nothing after it.", text)

    def test_the_work_cycle_is_the_same_for_every_agent(self):
        """A pack changes how a platform is built, never how a scenario is handled."""
        sentences = [
            "Look for ambiguity before writing code.",
            "do not choose. Record a spec question, skip that scenario",
            "For each scenario write the UI test first.",
            "Write the smallest amount of app code that makes the test pass.",
            "Follow the scenario literally: its starting data, its steps in order,"
            " its expected result.",
            "Never weaken or remove an assertion to get a pass.",
            "After three failed attempts on the same scenario, stop working on it.",
            "Report failures as they are; never describe a failing scenario as done.",
        ]
        for name in self.REPORT_HEADINGS:
            for sentence in sentences:
                self.assertIn(sentence, self.agent(name), "%s: %s" % (name, sentence))

    def test_each_agent_defines_the_report_format(self):
        for name in self.REPORT_HEADINGS:
            text = (ROOT / "agents" / (name + ".md")).read_text(encoding="utf-8")
            self.assertIn("\n%s\n" % self.REPORT_HEADINGS[name], text, name)
            for label in ["- Scenarios:", "- Tests:", "- Spec questions:", "- Stopped:", "- Notes:"]:
                self.assertIn(label, text, "%s %s" % (name, label))


class SkillsTest(unittest.TestCase):
    SKILLS = ["init", "status", "feature", "fix", "port"]
    ENTRY = "go"
    ALL = SKILLS + [ENTRY]

    def test_frontmatter(self):
        for name in self.ALL:
            fields = frontmatter(ROOT / "skills" / name / "SKILL.md")
            self.assertEqual(fields["name"], name)
            self.assertTrue(fields["description"].startswith("Use when"), name)

    def test_scripts_are_called_through_the_plugin_root(self):
        for name in self.ALL:
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            for script in re.findall(r"\S*(?:traceability|scaffold|platforms|visuals|porting)\.py", text):
                self.assertEqual(
                    script.lstrip('"'),
                    "${CLAUDE_PLUGIN_ROOT}/scripts/" + script.rsplit("/", 1)[-1],
                    name,
                )

    def test_every_skill_runs_the_traceability_check(self):
        for name in self.SKILLS:
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py", text, name)

    def test_feature_and_fix_share_the_not_green_section(self):
        sections = []
        for name in ["feature", "fix"]:
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            match = re.search(r"^## When the check is not green\n(.*?)(?=^## |\Z)", text, re.S | re.M)
            sections.append(match.group(1).strip() if match else "")
        self.assertTrue(sections[0], "feature has no such section")
        self.assertEqual(sections[0], sections[1])

    def test_the_not_green_section_says_what_to_do_with_what_is_outdated(self):
        text = self.skill("feature")
        self.assertIn("| `outdated`, and the list under the matrix names a file |", text)
        self.assertIn("| `outdated`, and the list under the matrix names the scenario |", text)
        for name in ["feature", "fix", "status"]:
            self.assertIn("`superato`", self.skill(name), name)
        self.assertIn("| outdated |", self.skill("status"))

    def shared(self, start, end):
        """A passage feature and fix must have word for word."""
        found = []
        for name in ["feature", "fix"]:
            text = self.skill(name)
            self.assertIn(start, text, name)
            found.append(text[text.index(start):text.index(end, text.index(start))])
        self.assertEqual(found[0], found[1])
        return found[0]

    def test_feature_and_fix_look_for_uncommitted_work_first(self):
        passage = self.shared("**Uncommitted work.**", "\n\nList the platforms")
        self.assertIn("git status --short -- . ':!trace'", passage)
        self.assertIn("Go on only when", passage)
        self.assertIn(
            "**What it left uncommitted in `spec/` was never approved**: show the diff and ask for the approval "
            "before any agent works on it, and after the yes put it on its branch, as **Working branch** says, "
            "and commit it as `spec: <summary>`.", passage,
        )

    def test_feature_and_fix_record_what_the_agents_checked(self):
        passage = self.shared("**Record what passed.**", "\n\nCollect all questions")
        self.assertIn(
            '"${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" . --confirm <platform key>', passage
        )
        self.assertIn("before the spec changes again", passage)
        self.assertIn("Never record a scenario its agent did not report as `pass`", passage)

    def test_fix_writes_the_rule_a_spec_gap_decides(self):
        """A scenario alone leaves the Rules of the feature silent on what was decided."""
        text = self.skill("fix")
        step = text[text.index("### 3. Regression scenario"):text.index("### 4. Dispatch")]
        self.assertIn("also write what was decided among the rules of the feature", step)
        self.assertIn("When a rule already there says otherwise, change that rule", step)
        self.assertIn("What the rule says beyond the regression scenario gets a scenario of its own", step)
        reports = text[text.index("### 5. Handle the reports"):text.index("### 6. Check and commit")]
        self.assertIn("write the answer into the spec, the rule as well as the scenario", reports)

    def test_feature_and_fix_share_the_section_on_the_look(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn('"${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .', section)
        self.assertIn("`multipla:%s`" % p.REVIEWER_AGENT, section)
        self.assertIn("After three rounds on the same reference stop correcting", section)
        self.assertIn("Only the user approves a look, also when the reviewer found nothing", section)
        for label in ("approvato", "da rivedere", "cambiato", "manca"):
            self.assertIn("`%s`" % label, section)
        for name in ["feature", "fix"]:
            text = self.skill(name)
            self.assertIn("and so must the check of **The look of the screens**", text, name)
            self.assertIn("until that check exits with 0 too. Then commit each", text, name)
            self.assertIn("spec/brand/tokens.json, spec/ui/<screen>.md\n", text, name)

    def test_the_accepted_looks_are_recorded_before_anything_runs_again(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn(
            "before any new dispatch or test run, because a new run replaces the captures they saw",
            section,
        )
        self.assertIn("show the page again afterwards", section)
        self.assertLess(
            section.index("--approve <platform key>"),
            section.index("it goes back to step 3 in their words"),
        )

    def test_what_the_reviewer_left_unclear_is_settled_before_the_user_approves(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn('Read `Unclear` in every report, whatever the verdict says, "same" included', section)
        self.assertIn("ask the user which one holds", section)
        self.assertIn("have the pair reviewed again", section)
        self.assertIn("never choose between them yourself", section)
        self.assertIn("A pair that was not compared is never shown as reviewed", section)
        self.assertIn(
            "A difference the reviewer is not sure of is a note for the user, never a defect to send back",
            section,
        )

    def test_a_reference_error_is_corrected_where_the_message_says(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn(
            "correct what the message names, wherever it says (a layout file, a picture, the `Reference` "
            "line of a scenario or `trace/ui/notes.json`)",
            section,
        )
        self.assertIn("changes what a screen should look like, it is the user's to approve", section)

    def test_a_layout_file_needs_no_reference(self):
        text = self.skill("feature")
        self.assertIn("A screen with references has one table below the words", text)
        self.assertNotIn("Below the words it has one table", text)

    def test_a_brand_change_supersedes_the_pictures_that_show_the_old_brand(self):
        text = self.skill("feature")
        self.assertIn(
            "follow **Setting a picture aside** for the references that show it, as **References** says", text)
        self.assertIn(
            "every reference with a picture, shared or of one platform, that shows a changed token or asset", text
        )
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn(
            "When the brand changes, that is everything the picture shows apart from the changed values", section)
        self.assertIn("Where the layout states the old value, correct it; what else the words need is in that "
                      "procedure", text)
        self.assertNotIn("no words to change", text)
        self.assertIn("`Brand: changed` already renews the captures", text)

    def test_a_defect_is_filtered_before_it_goes_back_to_the_agent(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn("Do not send back a defect the agent reported on a `look:` line", section)
        self.assertIn("`trace/ui/<platform key>/<reference>.png`", section)
        self.assertIn("that this change did not ask to alter", section)
        self.assertIn("who accepts it or asks for another attempt", section)

    def test_fix_excepts_a_look_a_reference_decides_from_the_regression_test(self):
        text = self.skill("fix")
        rules = text[text.index("## Rules"):text.index("## Platforms and languages")]
        self.assertEqual(rules.count("a look that a reference already decides"), 2)
        self.assertIn("a reference of that state and mode", text)
        self.assertIn("propose one, which is added through `/multipla:feature`, or follow the table", text)
        self.assertIn("with `spec/brand/tokens.json`", text)
        self.assertIn("ask for the mode, the state, the device and the text size", text)
        self.assertIn("A bug in the look has no failing test", text)
        self.assertIn(
            "was `approved` before the dispatch and is still `approved` right after the agent's run, "
            "before the user approves again", text
        )
        bug = text[text.index("**A bug in how a screen looks.**"):text.index("### 3. Regression scenario")]
        self.assertIn("run the check of **The look of the screens** first", bug)
        self.assertIn("the status of each pair and its capture file", bug)
        self.assertIn("run the platform's tests before deciding that the bug is not reproduced", bug)
        self.assertIn("For an approved pair the capture is `trace/ui/<platform key>/<reference>.png`", bug)
        self.assertIn("the reference and the approved look", text[text.index("### 7. Summary"):])

    def look_procedures(self):
        """The shared section on the look, cut where its two procedures start."""
        section = self.shared("## The look of the screens", "\n## Working branch")
        aside, new = section.index("\n**Setting a picture aside.**"), section.index("\n**A new picture.**")
        self.assertLess(aside, new)
        return section[:aside], section[aside:new], section[new:]

    def test_words_that_hold_against_a_picture_supersede_it(self):
        steps, aside, _ = self.look_procedures()
        self.assertIn("The words hold and there is no new picture: follow **Setting a picture aside**", steps)
        words = "add to the layout what the picture shows that still holds and the words do not say"
        self.assertIn(words, aside)
        self.assertIn("With the user's approval", aside)
        self.assertLess(aside.index(words), aside.index('visuals.py" . --supersede <reference>'))
        kept = ("First commit the pictures of single platforms that are not committed yet, or keep a copy "
                "outside `spec/`: the command deletes them")
        self.assertIn(kept, aside)
        self.assertLess(aside.index(kept), aside.index('visuals.py" . --supersede <reference>'))
        self.assertIn("reviewed again on every platform", aside)
        self.assertIn("earlier approvals lapse: tell the user", aside)

    def test_there_is_one_procedure_to_set_a_picture_aside(self):
        """Written twice, the two copies said different things."""
        for name in ["feature", "fix"]:
            self.assertEqual(self.skill(name).count("--supersede <reference>"), 1, name)
        text = self.skill("feature")
        references = text[text.index("**References.**"):text.index("Check every scenario before showing it")]
        self.assertIn("**Setting a picture aside**", references)
        self.assertIn("**A new picture**", references)

    def test_a_new_picture_replaces_the_one_that_was_followed(self):
        steps, _, new = self.look_procedures()
        self.assertIn("The user gives a new picture: follow **A new picture**", steps)
        order = [new.index(part) for part in (
            "Run the `--supersede` command", "Save the new picture as `spec/ui/<screen>/<state>.<mode>.png`",
            "set `Source` to `captured`", "Run the check of this section",
            "tell the user that the earlier approvals lapsed")]
        self.assertEqual(order, sorted(order))
        self.assertIn("`spec/ui/<screen>/<state>.<mode>.<platform key>.png`", new)
        self.assertIn("only the approval of that platform lapses", new)

    def test_an_exit_code_of_one_is_not_a_command_that_failed(self):
        steps, aside, _ = self.look_procedures()
        approval = steps[steps.index("5. **The user approves.**"):]
        self.assertIn(
            "It exits with 1 while other looks are not approved yet: that does not mean that it failed",
            approval)
        self.assertIn("`was not approved`", approval)
        self.assertIn(
            "It exits with 1 because looks are not approved now, not because it failed", aside)

    def test_the_text_of_a_note_is_safe_in_a_shell(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        step = section[section.index("4. **What is left.**"):section.index("5. **The user approves.**")]
        self.assertIn('--note <platform key> <reference> "<difference>"', step)
        self.assertIn(
            "Keep the double quotes around the text, and write no backtick, dollar sign, backslash or "
            "double quote in it", step)
        self.assertIn("Repeat `--note` in the same command", step)

    def test_once_the_user_has_looked_only_what_they_named_is_open(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        defects = section[section.index("3. **Defects.**"):section.index("4. **What is left.**")]
        self.assertIn(
            "that this change did not ask to alter, or one already visible in the capture the user saw "
            "on the page and did not name: it is a note for the user", defects)
        approval = section[section.index("5. **The user approves.**"):]
        self.assertIn("Only then send back, of what they saw, only what they named", approval)
        self.assertIn(
            "The rest of what they saw is not corrected further, also in a pair they accept except for "
            "one point, but it is approved only when they say so, and the layout gains only what they "
            "named.", approval)
        self.assertNotIn("settled", approval)

    def test_a_request_that_changes_what_the_app_does_goes_through_the_spec(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        approval = section[section.index("5. **The user approves.**"):]
        self.assertIn(
            "when what they ask changes what the app does, such as following the text size of the "
            "system, it is a change of the spec like any other: show the rule and the scenario, wait "
            "for the yes, and dispatch the scenario under `Implement` or `Changed`, not as a `Look` line, "
            "to every platform unless they limit it.", approval)

    def test_a_note_is_only_for_what_the_user_should_see(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        step = section[section.index("--note <platform key>"):section.index("5. **The user approves.**")]
        self.assertIn("exits with 0 once the note is recorded, also while the look is not approved", step)
        self.assertIn(
            "A note is for what the user should see on the page: never write one to try the command.", step)

    def test_three_rounds_leave_the_user_a_way_out(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        for way in ("accept it as it is", "with the count starting over",
                    "change the words or the picture", "stop here, with the work uncommitted"):
            self.assertIn(way, section)

    def test_nothing_is_said_about_looks_where_there_are_no_references(self):
        silent = "say nothing about looks, pictures or references to the user"
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn(silent, section)
        self.assertIn(silent, self.skill("status"))

    def test_feature_checks_spec_ui_before_approval(self):
        text = self.skill("feature")
        written = text[text.index("### 3. Write the spec"):text.index("### 4. Approval")]
        self.assertIn("When the change touched `spec/ui/`", written)
        self.assertIn('visuals.py" .\n', written)
        self.assertIn("A picture is a PNG", written)
        dispatch = text[text.index("### 5. Dispatch"):text.index("### 6. Handle")]
        self.assertIn("When a scenario of the brief names a reference, a platform without a pack", dispatch)
        self.assertIn("whose contract has no `captures` gets the field", dispatch)

    def test_a_measure_of_a_reviewer_is_checked_before_it_is_used(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn(
            "A size or a color in a report is an estimate: measure it on the pixels of both pictures before it goes "
            "back to an agent or into the words. Do the same when two reports contradict each other.", section)
        self.assertIn("Without a picture, measure the capture against the words.", section)
        self.assertIn("<the defects, with the values you measured in place of the estimates>", section)

    def test_a_difference_the_user_already_decided_is_not_asked_again(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn("When the words themselves say that the picture differs there, the user has already answered: the "
                      "words hold, the picture stays, and nothing is asked.", section)

    def test_the_user_hears_what_the_session_decided(self):
        text = self.skill("feature")
        approval = text[text.index("### 4. Approval"):text.index("### 5. ")]
        self.assertIn("With the diff, list in plain words every rule, text and default that you decided and the user "
                      "did not say.", approval)
        self.assertIn("ask the user to look at the icon of the app on each device", text[text.index("### 8. Summary"):])

    def test_a_fix_leaves_nothing_to_the_day_either(self):
        self.assertIn("Where a text follows the date, the language or the region of the device, state the day and the "
                      "language it starts from.", self.skill("fix"))

    def test_the_form_of_approve_is_said(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn("One command per platform: its key first, then the references with spaces between them.", section)

    def test_the_words_of_a_look_leave_no_value_to_the_agents(self):
        """Two platforms chose two greys and two sizes wherever nobody gave one."""
        text = self.skill("feature")
        references = text[text.index("**References.**"):text.index("Check every scenario before showing it:")]
        for sentence in (
            "**The words give every value an agent would otherwise choose.**",
            "Measure sizes and colors on the pixels of the picture, in the logical units of the device, the light and "
            "the dark mode each on its own; do not estimate them.",
            "Open every picture there is of that screen first",
            "Name each icon by its file in `spec/brand/assets/`, and by its code in a font of icons.",
        ):
            self.assertIn(sentence, references)

    def test_a_scenario_leaves_nothing_to_the_device_or_the_day(self):
        text = self.skill("feature")
        checks = text[text.index("Check every scenario before showing it:"):text.index("Then check that the spec can be read:")]
        for sentence in (
            "Where a text follows the date, the language or the region of the device, a rule says so, and the scenario "
            "states the day and the language it starts from.",
            "Where a control can be out of use, the spec says when, and how that looks.",
            "Where only a part of a row or of a block answers, the spec says which.",
        ):
            self.assertIn(sentence, checks)

    def test_only_what_changed_is_reviewed_again(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn("only the pairs whose capture or reference changed since their last review", section)
        self.assertIn("a short digest of its capture", section)
        self.assertIn("whose digest is still the one of its last review did not change", section)

    def test_the_first_check_of_the_look_is_silent_where_there_are_no_references(self):
        text = self.skill("feature")
        start = text[text.index("### 1. Starting point"):text.index("### 2. Functional dialogue")]
        self.assertIn("When there are no references, tell the user nothing about them", start)

    def test_a_look_line_counts_in_the_brief(self):
        for name in ["feature", "fix"]:
            self.assertIn("the scenarios or the `Look` lines of the brief name", self.skill(name), name)
        self.assertIn("all three lists would be `none` for it and it has no `Look` line", self.skill("feature"))

    def test_the_spec_edits_of_the_look_are_committed_and_both_checks_close(self):
        section = self.shared("## The look of the screens", "\n## Working branch")
        self.assertIn(
            "Every edit of `spec/` made while following this section, and every picture an approval adds "
            "to `spec/ui/`, is committed as `spec: look of <screen>`, except the rule and the scenario of "
            "a request that is more than look: they are committed as any other change of the spec.", section)
        self.assertEqual(section.count("`spec: look of <screen>`"), 1)
        self.assertIn("Both checks must exit with 0 right before the commit of the platforms", section)
        self.assertIn("run the matrix again", section)

    def test_feature_supersedes_a_reference_before_its_screen_changes(self):
        text = self.skill("feature")
        self.assertIn("change the words first", text)
        self.assertIn('visuals.py" . --supersede <reference>', text)
        self.assertIn("| `cart.full.light` | all | 393 x 852 | captured |", text)

    def test_a_request_about_the_look_reaches_feature(self):
        for name in ["feature", self.ENTRY]:
            description = frontmatter(ROOT / "skills" / name / "SKILL.md")["description"]
            self.assertIn("how a screen looks", description, name)
        entry = self.skill(self.ENTRY)
        row = next(line for line in entry.splitlines() if "or wants to change what it does" in line)
        self.assertIn("how a screen looks", row)
        self.assertIn("`multipla:feature`", row)
        text = self.skill("feature")
        dialogue = text[text.index("### 2. Functional dialogue"):text.index("### 3. Write the spec")]
        self.assertIn("When only the look of a screen changes, agree on the words of `spec/ui/", dialogue)
        self.assertIn("or on the picture the user gives", dialogue)
        self.assertIn("a new scenario is needed only when", dialogue)

    def test_a_look_that_differs_from_an_approved_reference_is_a_bug(self):
        """So that feature and fix do not claim the same request."""
        entry = self.skill(self.ENTRY)
        row = next(line for line in entry.splitlines() if "the app does something wrong" in line)
        self.assertIn("a screen no longer looks as agreed", row)
        self.assertIn("`multipla:fix`", row)
        text = self.skill("feature")
        dialogue = text[text.index("### 2. Functional dialogue"):text.index("### 3. Write the spec")]
        self.assertIn("A screen that differs from a look already approved is a bug: continue with "
                      "`/multipla:fix`", dialogue)

    def test_fix_treats_a_reference_as_the_check_of_a_look(self):
        text = self.skill("fix")
        self.assertIn("the reference already is its check: write no scenario", text)
        self.assertIn("`Look: <reference>: <what the user saw>`", text)

    def test_status_shows_the_looks_that_are_not_approved(self):
        text = self.skill("status")
        self.assertIn('"${CLAUDE_PLUGIN_ROOT}/scripts/visuals.py" .', text)
        for label in ("| missing | There is no capture", "| to review |", "| changed |"):
            self.assertIn(label, text)

    def skill(self, name):
        return (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")

    def test_a_reference_is_a_reason_to_change_code(self):
        """The first invariant names all three reasons, wherever it is written."""
        reasons = "without a scenario, a visual reference or a brand token that asks for it"
        for path in ("skills/feature/SKILL.md", "README.md", ".claude/CLAUDE.md"):
            self.assertIn(reasons, (ROOT / path).read_text(encoding="utf-8"), path)

    def test_no_skill_names_a_platform(self):
        """Platforms come from the catalog, so adding one changes no skill."""
        words = [platform.key for platform in p.CATALOG] + [platform.agent for platform in p.CATALOG]
        named = re.compile(r"(?<![\w-])(?:%s)(?![\w-])" % "|".join(map(re.escape, words)))
        tools = re.compile(r"xcodebuild|xcodegen|simctl|gradle|swift|kotlin", re.I)
        for name in self.ALL:
            text = self.skill(name)
            self.assertEqual(named.findall(text), [], name)
            self.assertEqual(tools.findall(text), [], name)

    def platforms_and_languages_section(self, name):
        match = re.search(
            r"^## Platforms and languages\n(.*?)(?=^## |\Z)", self.skill(name), re.S | re.M
        )
        self.assertTrue(match, "%s has no Platforms and languages section" % name)
        return match.group(1).strip()

    def test_feature_fix_and_status_share_the_platforms_and_languages_section(self):
        sections = [self.platforms_and_languages_section(name) for name in ["feature", "fix", "status"]]
        self.assertEqual(sections[0], sections[1])
        self.assertEqual(sections[0], sections[2])

    def test_feature_fix_and_status_ask_the_catalog_for_the_active_platforms(self):
        section = self.platforms_and_languages_section("feature")
        self.assertIn('python3 "${CLAUDE_PLUGIN_ROOT}/scripts/platforms.py" active .', section)
        self.assertIn("Never assume which platforms a repository has", section)

    def test_feature_fix_and_status_talk_in_the_conversation_language(self):
        section = self.platforms_and_languages_section("feature")
        self.assertIn("Talk to the user in the language `conversation_language` names", section)
        self.assertIn("is in the language `spec_language` names", section)

    def test_scenarios_are_written_in_words_that_hold_on_every_platform(self):
        for name in ["feature", "fix"]:
            self.assertIn("in words that hold on every platform", self.skill(name), name)

    def test_init_asks_the_languages_then_the_product_then_proposes(self):
        text = self.skill("init")
        steps = [
            "### 1. Target folder", "### 2. Languages", "### 3. Discovery", "### 4. Proposal",
            "### 5. Settings", "### 6. Toolchain check", "### 7. Configuration", "### 8. Scaffold",
            "### 9. Bootstrap", "### 10. Prove the chain",
        ]
        positions = [text.find(step) for step in steps]
        self.assertNotIn(-1, positions)
        self.assertEqual(positions, sorted(positions))

    def test_init_asks_two_languages_and_saves_both(self):
        text = self.skill("init")
        self.assertIn("**Conversation language.**", text)
        self.assertIn("**Spec language.**", text)
        self.assertIn('"conversation_language": "<code>"', text)
        self.assertIn('"spec_language": "<code>"', text)

    def test_init_reads_the_catalog(self):
        self.assertIn(
            'python3 "${CLAUDE_PLUGIN_ROOT}/scripts/platforms.py" catalog', self.skill("init")
        )

    def test_init_understands_before_it_proposes(self):
        text = self.skill("init")
        self.assertIn("Offer no platform before the user has confirmed the discovery", text)
        self.assertIn("Propose two or three setups", text)

    def test_init_says_what_a_platform_without_a_pack_costs(self):
        text = self.skill("init")
        self.assertIn("each with whether it has a pack", text)
        self.assertIn("its project is generated now and proven only by the launch scenario", text)

    def test_init_stops_when_nothing_can_be_built_here(self):
        self.assertIn("Create nothing", self.skill("init"))

    def test_init_bootstraps_the_platforms_without_a_pack(self):
        text = self.skill("init")
        self.assertIn("`to bootstrap:`", text)
        self.assertIn("Bootstrap: yes", text)
        self.assertIn("Never write the code of a platform yourself", text)

    def test_init_bootstraps_from_the_platform_list_not_from_memory(self):
        text = self.skill("init")
        step = text[text.index("### 9. Bootstrap"):text.index("### 10. Prove the chain")]
        self.assertIn("every platform whose **Pack** column says `no`", step)
        self.assertIn("Do not run the scaffold again", step)

    def test_a_contract_value_that_cannot_be_kept_is_corrected_by_the_orchestrator(self):
        self.assertIn(
            "on a line that starts with `contract:`",
            (ROOT / "agents" / "platform.md").read_text(encoding="utf-8"),
        )
        for name in ["init", "feature", "fix"]:
            text = self.skill(name)
            self.assertIn("a `contract:` line under `Notes`", text, name)
            self.assertIn("in `multipla.json` yourself", text, name)

    def test_the_bootstrap_can_be_repeated(self):
        text = (ROOT / "agents" / "platform.md").read_text(encoding="utf-8")
        self.assertIn("complete it instead of starting over", text)

    def test_the_entry_skill_knows_every_other_skill(self):
        text = self.skill(self.ENTRY)
        for name in self.SKILLS:
            self.assertIn("`multipla:%s`" % name, text, name)

    def test_the_entry_skill_decides_and_hands_over(self):
        text = self.skill(self.ENTRY)
        self.assertIn("The user never has to know which command exists", text)
        self.assertIn("Never do the work of another skill yourself", text)
        self.assertIn("Invoke it with the Skill tool", text)
        self.assertIn("Do not ask the user which command they want", text)
        self.assertIn("One request at a time", text)

    def test_the_entry_skill_leaves_bug_or_change_to_fix_when_in_doubt(self):
        text = self.skill(self.ENTRY)
        self.assertIn("When in doubt between the two, continue with `multipla:fix`", text)
        self.assertIn("Stop here and continue with `/multipla:feature`", self.skill("fix"))

    def test_the_entry_skill_does_nothing_in_a_repository_that_is_not_one(self):
        text = self.skill(self.ENTRY)
        self.assertIn("this is not a multipla repository", text)
        self.assertIn("create nothing", text)

    def test_an_app_repository_sends_every_request_to_the_entry_skill(self):
        guide = (ROOT / "templates" / "repo" / "CLAUDE.md").read_text(encoding="utf-8")
        self.assertIn("invoke the skill `multipla:go` before anything else", guide)
        self.assertIn("how a screen looks", guide)
        self.assertIn("This comes before any other skill", guide)
        self.assertIn("A platform agent", guide)
        self.assertIn("git add multipla.json CLAUDE.md spec trace", self.skill("init"))

    def test_the_readme_starts_from_the_entry_skill(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        commands = readme[readme.index("## Commands"):]
        self.assertLess(commands.index("`/multipla:go`"), commands.index("`/multipla:init`"))

    def test_the_readme_says_how_to_install_and_start_before_how_it_works(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        install, start, works = (readme.index(title) for title in ["## Install", "## Quick start", "## How it works"])
        self.assertLess(install, start)
        self.assertLess(start, works)
        # A reader meets the install commands on the first screen.
        self.assertLess(len(readme[:install].splitlines()), 12)
        self.assertIn("/plugin install multipla@markjackmilian", readme[install:start])
        self.assertIn("/multipla:go", readme[start:works])

    def test_the_brief_names_the_platform(self):
        for name in ["init", "feature", "fix"]:
            self.assertIn("\nPlatform: <platform key>\n", self.skill(name), name)

    def test_the_brief_carries_the_skills_of_the_agent(self):
        for name in ["init", "feature", "fix"]:
            text = self.skill(name)
            self.assertIn("\nSkills: <", text, name)
            self.assertIn("a `skill:` line under `Notes`", text, name)

    def test_a_choice_of_an_agent_is_settled_in_the_spec(self):
        for name in ["feature", "fix"]:
            text = self.skill(name)
            self.assertIn("a `choice:` line under `Notes`", text, name)
            self.assertIn("also when the user keeps what the agent chose", text, name)
            self.assertIn("Leave out what only one platform can have", text, name)
            self.assertIn("may differ between platforms, leave the spec as it is", text, name)

    def test_the_platform_list_gives_the_skills(self):
        self.assertIn("the skills each agent works with", self.platforms_and_languages_section("feature"))

    def test_init_gets_a_yes_before_it_creates_files(self):
        text = self.skill("init")
        step = text[text.index("### 7. Configuration"):text.index("### 8. Scaffold")]
        self.assertIn("in plain words, not as JSON", step)
        self.assertIn("Wait for the user's yes before the scaffold", step)

    def test_init_asks_which_skills_the_agents_work_with(self):
        text = self.skill("init")
        self.assertIn("**Skills for the agents.**", text)
        self.assertIn('"agent_skills": [', text)
        self.assertIn("an agent cannot use a skill that is not installed", text)
        self.assertIn("The default is none", text)

    def test_no_skill_names_somebody_else_s_skill_as_required(self):
        """The plugin prescribes no method: other people's skills appear only as examples."""
        for name in self.ALL:
            self.assertNotIn("superpowers", self.skill(name), name)
        for name in AgentsTest.REPORT_HEADINGS:
            text = (ROOT / "agents" / (name + ".md")).read_text(encoding="utf-8")
            self.assertNotIn("superpowers", text, name)

    def test_init_checks_python_before_it_runs_a_script(self):
        text = self.skill("init")
        self.assertLess(text.index("python3 --version"), text.index("scripts/platforms.py"))

    def test_init_keeps_the_answers_of_an_interrupted_run(self):
        text = self.skill("init")
        self.assertIn("write what has been decided so far in `multipla-init.md`", text)
        target = text[text.index("### 1. Target folder"):text.index("### 2. Languages")]
        self.assertIn("`multipla-init.md`", target)
        self.assertIn("rm -f multipla-init.md", text)
        for line in re.findall(r"^git add .*$", text, re.M):
            self.assertNotIn("multipla-init.md", line)

    def test_init_chooses_only_platforms_this_machine_can_build(self):
        text = self.skill("init")
        self.assertIn("The chosen platforms are always ones this machine can build and test", text)

    def test_init_proposes_only_what_this_machine_can_build(self):
        self.assertIn("**Builds on**", self.skill("init"))

    def test_init_has_no_fixed_product_type(self):
        self.assertNotIn('"product"', self.skill("init"))

    def test_init_translates_a_spec_without_a_template(self):
        self.assertIn("`spec template:`", self.skill("init"))

    def working_branch_section(self, name):
        text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        match = re.search(r"^## Working branch\n(.*?)(?=^## |\Z)", text, re.S | re.M)
        self.assertTrue(match, "%s has no Working branch section" % name)
        return text, match.group(1)

    def test_feature_and_fix_create_one_branch_per_change(self):
        for name, branch in [("feature", "feature/F-<nnn>-<slug>"), ("fix", "fix/SC-<nnn>-<slug>")]:
            _, section = self.working_branch_section(name)
            self.assertIn("git branch --show-current", section, name)
            self.assertIn("git switch -c " + branch, section, name)
            self.assertIn("never one branch per platform", section, name)

    def test_feature_and_fix_keep_a_branch_the_user_chose(self):
        for name in ["feature", "fix"]:
            _, section = self.working_branch_section(name)
            self.assertIn("Stay on that branch", section, name)

    def test_feature_and_fix_never_merge_or_push_the_branch(self):
        for name in ["feature", "fix"]:
            _, section = self.working_branch_section(name)
            self.assertIn("Never merge the branch and never push it", section, name)

    def test_every_commit_step_comes_after_the_working_branch(self):
        for name in ["feature", "fix"]:
            text, _ = self.working_branch_section(name)
            self.assertLess(text.index("## Working branch"), text.index("git commit"), name)
            steps = text[text.index("## Steps"):]
            first_commit = steps[:steps.index("git commit")]
            self.assertIn("**Working branch**", first_commit, name)

    def test_agents_never_switch_branch(self):
        for name in ["ios-swift", "android-kotlin", "platform"]:
            text = (ROOT / "agents" / (name + ".md")).read_text(encoding="utf-8")
            self.assertIn("never switch branch", text, name)


if __name__ == "__main__":
    unittest.main()
