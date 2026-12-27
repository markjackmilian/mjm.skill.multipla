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
        for name in ["ios-swift", "android-kotlin"]:
            text = (ROOT / "agents" / (name + ".md")).read_text(encoding="utf-8")
            self.assertIn("never switch branch", text, name)


if __name__ == "__main__":
    unittest.main()
