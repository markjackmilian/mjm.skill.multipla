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
    REPORT_HEADINGS = {"ios-swift": "## iOS report", "android-kotlin": "## Android report"}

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
            self.assertIn("\n%s\n" % self.REPORT_HEADINGS[name], text, name)
            for label in ["- Scenarios:", "- Tests:", "- Spec questions:", "- Stopped:", "- Notes:"]:
                self.assertIn(label, text, "%s %s" % (name, label))


class SkillsTest(unittest.TestCase):
    SKILLS = ["init", "status", "feature", "fix"]

    def test_frontmatter(self):
        for name in self.SKILLS:
            fields = frontmatter(ROOT / "skills" / name / "SKILL.md")
            self.assertEqual(fields["name"], name)
            self.assertTrue(fields["description"].startswith("Use when"), name)

    def test_scripts_are_called_through_the_plugin_root(self):
        for name in self.SKILLS:
            text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
            for script in re.findall(r"\S*(?:traceability|scaffold)\.py", text):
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


if __name__ == "__main__":
    unittest.main()
