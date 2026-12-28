from __future__ import annotations

import contextlib
import fnmatch
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import porting as p  # noqa: E402
from test_pictures import png  # noqa: E402

CART = "class Cart {\n  add(item) {\n    if (items.has(item)) items[item]++;\n  }\n}\n"
ENTRY = {
    "kind": "rule",
    "feature": "cart",
    "what": "An item added twice counts twice",
    "evidence": ["lib/cart.x:2-4"],
    "differs_by_system": None,
    "doubt": None,
    "out_of_scope": None,
}
CONFIG = {
    "name": "Shop",
    "spec_language": "en",
    "platforms": {
        "cli": {
            "label": "Command line",
            "built_with": "Python 3",
            "contract": {
                "tests": "cli/tests/*.py",
                "test_name": r"def\s+(test_\w+)\s*\(",
                "results": "cli/build/results",
                "results_format": "junit",
                "logs": ["cli/build/test.log"],
                "captures": "cli/build/captures",
            },
        }
    },
}
SPEC = """# F-001 Cart

### SC-001 The app launches
- Then: `app.root` is visible

### SC-002 An item added twice
- Given: "Milk" in the cart
- When: I add "Milk"
- Then: `cart.items` shows "Milk 2"
- Reference: cart.full.light
"""
LAYOUT = """# Cart

The title is at the top.

| Reference | Platforms | Device | Source |
|---|---|---|---|
| `cart.full.light` | all | 393 x 852 | captured |
"""
TOKENS = {"colors": {"primary": {"light": "#112233", "dark": "#445566"}}}
GREY = png(20, 20, lambda x, y: (128, 128, 128))


def entry(**changes):
    return dict(ENTRY, **changes)


class PortCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name).resolve()
        self.old, self.repo = base / "old", base / "new"
        self.repo.mkdir()
        self.write(self.old, "lib/cart.x", CART)
        self.write(self.old, "art/logo.png", GREY)

    def write(self, base, name, content):
        path = base / name
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(content, dict):
            content = json.dumps(content)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))
        return path

    def run_script(self, *arguments):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            code = p.main([str(self.repo)] + list(arguments))
        self.err = err.getvalue()
        return code, out.getvalue()

    def done(self, *arguments):
        code, out = self.run_script(*arguments)
        self.assertEqual(code, 0, self.err + out)
        return out

    def refused(self, *arguments, says=""):
        before = (self.repo / p.MAP).read_text("utf-8") if (self.repo / p.MAP).is_file() else None
        code, out = self.run_script(*arguments)
        self.assertEqual(code, 2, out)
        self.assertIn(says, self.err)
        after = (self.repo / p.MAP).read_text("utf-8") if (self.repo / p.MAP).is_file() else None
        self.assertEqual(before, after)

    def map(self):
        return json.loads((self.repo / p.MAP).read_text("utf-8"))

    def entries(self):
        return {e["id"]: e for e in self.map()["entries"]}

    def decided(self, name, decision, reason=None):
        """What --decide writes, without it."""
        content = self.map()
        for item in content["entries"]:
            if item["id"] == name:
                item.update(decision=decision, reason=reason)
        self.write(self.repo, p.MAP, content)

    def inventory(self, *entries, ignored=(), name="cart"):
        content = {"entries": list(entries), "ignored": list(ignored)}
        self.write(self.repo, "port/inventory/%s.json" % name, content)

    def join(self, *entries, **more):
        self.done("--brief", "cart")
        self.inventory(*entries, **more)
        return self.done("--join")

    def started(self, *entries):
        self.done("--source", str(self.old))
        self.join(*entries, ignored=[{"path": "art/**", "reason": "an example"}])

    def git(self, *arguments):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(arguments),
            cwd=str(self.old), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    def old_in_git(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")

    def create_app(self, passing=True):
        self.write(self.repo, "multipla.json", CONFIG)
        self.write(self.repo, "spec/features/F-001-cart.md", SPEC)
        self.write(self.repo, "spec/brand/tokens.json", TOKENS)
        self.write(self.repo, "spec/ui/cart.md", LAYOUT)
        self.write(self.repo, "spec/ui/cart/full.light.png", GREY)
        self.write(self.repo, "cli/tests/a.py", "def test_SC001_a():\n    pass\ndef test_SC002_b():\n    pass\n")
        self.write(
            self.repo, "cli/build/results/r.xml",
            '<testsuite><testcase name="test_SC001_a"/><testcase name="test_SC002_b">%s</testcase></testsuite>'
            % ("" if passing else "<failure/>"),
        )
        self.write(self.repo, "cli/build/captures/cart.full.light.png", GREY)

    def approve(self):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(p.visuals.main([str(self.repo), "--approve", "cli", "cart.full.light"]), 0)


class SourceTest(PortCase):
    def test_a_port_starts_from_a_folder_it_never_writes_to(self):
        before = p.old_app.seal_of(self.old)
        self.done("--source", str(self.old))
        self.done("--brief", "cart")
        self.assertEqual(p.old_app.seal_of(self.old), before)
        self.assertEqual((self.repo / p.SOURCE).read_text("utf-8").strip(), str(self.old))
        ignored = (self.repo / "port/.gitignore").read_text("utf-8").split()
        self.assertEqual(ignored, [".source", ".seal.json", ".map.json.*.tmp", ".brief/", "inventory/"])

    def test_a_map_half_written_stays_out_of_git(self):
        """The name write_json uses until the map is whole, against the pattern git ignores."""
        self.done("--source", str(self.old))
        names = []
        replace = os.replace
        with mock.patch.object(p.os, "replace", side_effect=lambda a, b: (names.append(Path(a).name), replace(a, b))):
            self.done("--pin")
        ignored = (self.repo / "port/.gitignore").read_text("utf-8").split()
        self.assertEqual([[n for n in ignored if fnmatch.fnmatch(name, n)] for name in names], [[".map.json.*.tmp"]])

    def test_the_two_folders_are_apart(self):
        inside = self.old / "new"
        inside.mkdir()
        self.refused("--source", str(self.repo), says="folders of their own")
        self.refused("--source", str(self.old / "nowhere"), says="is not a folder")
        self.repo = inside
        self.refused("--source", str(self.old), says="folders of their own")

    def test_the_commit_is_recorded_with_what_was_not_committed(self):
        self.old_in_git()
        self.write(self.old, "lib/new.x", "one\n")
        out = self.done("--source", str(self.old))
        self.assertIn("uncommitted changes: lib/new.x", out)
        self.assertRegex(self.map()["source"]["commit"], r"^[0-9a-f]{40}$")

    def test_without_git_later_changes_cannot_be_seen(self):
        self.assertIn("cannot be detected", self.done("--source", str(self.old)))
        self.assertIsNone(self.map()["source"]["commit"])

    def test_an_old_app_git_does_not_follow_is_recorded_as_such(self):
        outer = self.repo.parent / "outer"
        outer.mkdir()
        subprocess.run(["git", "init", "-q", str(outer)], check=True)
        self.old = outer / "old"
        self.write(self.old, "lib/cart.x", CART)
        out = self.done("--source", str(self.old))
        self.assertIn("git does not follow this folder: later changes to the old app cannot be detected", out)
        self.assertEqual(self.map()["source"]["uncommitted"], {})
        self.assertIsNone(self.map()["source"]["commit"])

    def test_when_git_cannot_tell_the_old_app_is_recorded_as_not_followed(self):
        self.old_in_git()
        self.write(self.old, "lib/new.x", "one\n")
        with mock.patch.object(p.old_app, "uncommitted", return_value=None):
            out = self.done("--source", str(self.old))
        self.assertIn("git does not follow this folder", out)
        source = self.map()["source"]
        self.assertEqual((source["commit"], source["uncommitted"]), (None, {}))



class JoinTest(PortCase):
    def setUp(self):
        super().setUp()
        self.done("--source", str(self.old))

    def test_a_brief_holds_every_file_and_what_is_known_of_the_feature(self):
        self.join(entry(), entry(feature="other", what="Something else"))
        out = self.done("--brief", "cart")
        self.assertIn("2 files, 5 lines, 1 entries", out)
        brief = json.loads((self.repo / "port/.brief/cart.json").read_text("utf-8"))
        self.assertEqual(brief["files"], ["art/logo.png", "lib/cart.x"])
        self.assertEqual([e["id"] for e in brief["entries"]], ["P-001"])
        self.assertNotIn("decision", brief["entries"][0])

    def test_a_brief_can_cover_one_area(self):
        self.done("--brief", "code", "lib")
        brief = json.loads((self.repo / "port/.brief/code.json").read_text("utf-8"))
        self.assertEqual(brief["files"], ["lib/cart.x"])
        self.refused("--brief", "code", "nowhere", says="--brief: the old app has no file at: nowhere")

    def files_of_brief(self, name):
        return json.loads((self.repo / ("port/.brief/%s.json" % name)).read_text("utf-8"))["files"]

    def test_a_brief_takes_folders_and_files(self):
        self.write(self.old, "README.md", "a\n")
        self.write(self.old, "README.md.bak", "a\n")
        self.done("--brief", "top", "README.md", "art/")
        self.assertEqual(self.files_of_brief("top"), ["README.md", "art/logo.png"])

    def test_a_word_that_matches_nothing_refuses_the_brief(self):
        self.refused("--brief", "code", "lib", "nowhere", "lib/cart", "/",
                     says="--brief: the old app has no file at: nowhere, lib/cart, /")
        self.assertFalse((self.repo / "port/.brief/code.json").exists())
        self.assertFalse((self.repo / p.SEAL).exists())

    def test_a_dot_stands_for_the_whole_app(self):
        for words in ((".",), ("lib", "./")):
            self.done("--brief", "code", *words)
            self.assertEqual(self.files_of_brief("code"), ["art/logo.png", "lib/cart.x"], words)

    def test_a_line_left_out_by_mistake_is_taken_back(self):
        lines = [{"path": "art/**", "reason": "the store page"}, {"path": "**/*.x", "reason": "too much"}]
        self.join(ignored=lines)
        self.assertNotIn("Files nobody accounted for", self.run_script()[1])
        self.refused("--unignore", "**/*.x", "art", says="--unignore: not left out: art. Left out: art/**, **/*.x")
        self.assertEqual(self.done("--unignore", "**/*.x"), "no longer left out: **/*.x\n")
        self.assertEqual(self.map()["ignored"], lines[:1])
        self.assertIn("## Files nobody accounted for\n1: lib/cart.x", self.run_script()[1])

    def test_a_correction_uncovers_what_covered_the_entry(self):
        self.join(entry(), entry(what="Another"))
        content = self.map()
        for item in content["entries"]:
            item.update(decision="keep", covered_by=["SC-002"])
        self.write(self.repo, p.MAP, content)
        out = self.join(entry(id="P-001", what="Better words"), entry(id="P-002", what="Another", evidence=["lib/cart.x:3"]))
        self.assertIn("corrected: P-001, P-002\nto cover again: P-001\nto decide again: none\n", out)
        self.assertEqual(self.entries()["P-001"]["covered_by"], [])
        self.assertEqual(self.entries()["P-002"]["covered_by"], ["SC-002"])
        self.assertIn("to cover again: none", self.join(entry(id="P-001", what="Better words")))

    def test_a_withdrawn_entry_lets_go_of_what_covered_it(self):
        self.join(entry(), entry(what="Another"))
        content = self.map()
        content["entries"][0].update(decision="keep", covered_by=["SC-002", "cart.full.light"])
        self.write(self.repo, p.MAP, content)
        out = self.join({"id": "P-001", "withdrawn": "gone"}, {"id": "P-002", "withdrawn": "gone"})
        self.assertIn("withdrawn: P-001 (was keep; was covered by SC-002, cart.full.light), P-002\n", out)
        self.assertEqual(self.entries()["P-001"]["covered_by"], [])

    def test_a_reason_goes_with_a_decision_only(self):
        self.join(entry())
        for words in ((), ("--order", "cart"), ("--untouched",)):
            with self.subTest(words=words):
                self.refused(*words, "--reason", "why", says="--reason goes with --decide")

    def test_the_check_says_the_order(self):
        self.join(entry(), entry(feature="other"))
        self.assertRegex(self.run_script()[1], r"\nOld app: .*\nOrder: not set\n")
        self.done("--order", "other")
        self.assertRegex(self.run_script()[1], r"\nOld app: .*\nOrder: other, cart\n")

    def test_entries_get_ids_that_are_never_used_again(self):
        self.assertIn("added: P-001, P-002", self.join(entry(), entry(what="Another")))
        self.assertFalse(list((self.repo / p.INVENTORY).glob("*")))
        self.join({"id": "P-002", "withdrawn": "it is only in a comment"}, entry(what="A third"))
        entries = self.entries()
        self.assertEqual(sorted(entries), ["P-001", "P-002", "P-003"])
        self.assertEqual(entries["P-002"]["decision"], "drop")
        self.assertIn("only in a comment", entries["P-002"]["reason"])

    def test_the_same_file_joined_twice_adds_nothing(self):
        self.join(entry())
        self.assertIn("added: none", self.join(entry()))

    def test_a_correction_keeps_the_decision(self):
        self.join(entry())
        self.decided("P-001", "keep")
        self.assertIn("corrected: P-001", self.join(entry(id="P-001", what="Better words")))
        self.assertEqual(self.entries()["P-001"]["what"], "Better words")
        self.assertEqual(self.entries()["P-001"]["decision"], "keep")

    def test_a_new_doubt_reopens_a_decision(self):
        self.join(entry())
        self.decided("P-001", "keep")
        self.assertIn(
            "to decide again: P-001 (was keep)\n", self.join(entry(id="P-001", doubt="Twice or once?")),
        )
        self.assertIsNone(self.entries()["P-001"]["decision"])
        self.decided("P-001", "keep", "Twice")
        self.assertIn("to decide again: none", self.join(entry(id="P-001", doubt="Twice or once?", what="New")))
        self.assertEqual(self.entries()["P-001"]["decision"], "keep")

    def test_a_broken_file_joins_nothing_and_names_every_problem(self):
        self.done("--brief", "cart")
        self.inventory(
            entry(), entry(kind="feeling"), entry(evidence=["lib/none.x:1"]),
            entry(evidence=["lib/cart.x:4-90"]), entry(evidence=["lib/cart.x"]),
            entry(evidence=["../secret:1"]), entry(id="P-009"), entry(what=" "),
            ignored=[{"path": "x"}],
        )
        self.refused("--join", says="nothing was joined")
        for words in ("kind must be", "lib/none.x is not a file", "has 5 lines", "needs a line",
                      "evidence must be", "'P-009' is not in the map", "what must say", "needs a path and a reason"):
            self.assertIn(words, self.err)
        self.assertTrue((self.repo / "port/inventory/cart.json").is_file())

    def test_a_picture_is_cited_without_a_line(self):
        self.join(entry(kind="brand", evidence=["art/logo.png"]))
        self.assertIn("P-001", self.entries())

    def test_an_old_app_that_changed_during_the_reading_stops_the_join(self):
        self.done("--brief", "cart")
        self.done("--untouched")
        self.write(self.old, "lib/cart.x", "")
        code, out = self.run_script("--untouched")
        self.assertEqual((code, out), (1, "changed: lib/cart.x\n"))
        self.inventory(entry())
        self.refused("--join", says="the old app changed while it was read: lib/cart.x")

    def test_there_must_be_something_to_join(self):
        self.done("--brief", "cart")
        self.refused("--join", says="nothing to join")


    def test_the_map_is_replaced_whole_or_not_at_all(self):
        self.join(entry())
        before = (self.repo / p.MAP).read_bytes()
        self.done("--brief", "cart")
        self.inventory(entry(what="Better words"))
        with mock.patch.object(p.os, "replace", side_effect=OSError("disk full")):
            code, out = self.run_script("--join")
        self.assertEqual(code, 2, out)
        self.assertIn("disk full", self.err)
        self.assertEqual((self.repo / p.MAP).read_bytes(), before)
        self.assertTrue((self.repo / "port/inventory/cart.json").is_file())
        self.assertEqual(list((self.repo / p.PORT).glob(".*.tmp")), [])

    def test_a_text_that_cannot_be_encoded_is_not_written(self):
        with self.assertRaises(p.PortError):
            p.write_json(self.repo / "odd.json", {"what": "bad \ud800"})
        self.assertFalse((self.repo / "odd.json").exists())

    def test_a_text_that_cannot_be_written_is_refused_at_the_join(self):
        self.done("--brief", "cart")
        self.inventory(entry(what="bad \ud800"), ignored=[{"path": "x", "reason": "bad \ud800"}])
        before = (self.repo / p.MAP).read_bytes()
        self.refused("--join", says="nothing was joined")
        self.assertIn("UTF-8", self.err)
        self.assertNotIn("Traceback", self.err)
        self.assertEqual((self.repo / p.MAP).read_bytes(), before)

    def test_an_id_is_a_string_such_as_P_012(self):
        self.done("--brief", "cart")
        self.inventory(entry(id=["P-001"]), {"id": {"a": 1}, "withdrawn": "x"})
        self.refused("--join", says="nothing was joined")
        self.assertIn("id must be a string such as P-012", self.err)
        self.assertNotIn("Traceback", self.err)

    def test_a_file_nested_too_deeply_is_not_valid_json(self):
        self.done("--brief", "cart")
        self.write(self.repo, "port/inventory/cart.json", "[" * 100000 + "]" * 100000)
        self.refused("--join", says="is not valid JSON")

    def test_a_name_nobody_reads_is_refused(self):
        self.done("--brief", "cart")
        for content, word in (
            ({}, "entries"),
            ({"entires": []}, "entires"),
            ({"entries": [entry(doubts="Twice?")]}, "doubts"),
        ):
            with self.subTest(content=content):
                self.write(self.repo, "port/inventory/cart.json", content)
                self.refused("--join", says=word)
                self.assertTrue((self.repo / "port/inventory/cart.json").is_file())
        self.inventory()
        self.assertIn("added: none", self.done("--join"))

    def test_an_id_comes_once_per_join(self):
        self.join(entry())
        self.done("--brief", "cart")
        self.inventory(entry(id="P-001", what="A"), entry(id="P-001", what="B"))
        self.refused("--join", says="P-001")
        self.inventory(entry(id="P-001", what="A"), {"id": "P-001", "withdrawn": "x"})
        self.refused("--join", says="P-001")
        self.inventory(entry(id="P-001", what="A"))
        self.write(self.repo, "port/inventory/other.json", {"entries": [{"id": "P-001", "withdrawn": "x"}]})
        self.refused("--join", says="P-001")

    def test_a_withdrawn_entry_is_not_found_again(self):
        self.join(entry())
        self.join({"id": "P-001", "withdrawn": "it is only in a comment"})
        self.assertIn("added: P-002", self.join(entry()))
        self.assertEqual(self.entries()["P-002"]["decision"], None)

    def test_a_withdrawn_entry_is_not_in_a_brief(self):
        """A reader that finds the thing after all then writes it as new, and it is asked again."""
        self.join(entry(), entry(what="Another"))
        self.done("--decide", "drop", "P-002", "--reason", "nobody uses it")
        self.join({"id": "P-001", "withdrawn": "it is only in a comment"})
        self.assertIn("1 entries", self.done("--brief", "cart"))
        brief = json.loads((self.repo / "port/.brief/cart.json").read_text("utf-8"))
        self.assertEqual([e["id"] for e in brief["entries"]], ["P-002"])

    def test_a_withdrawn_entry_that_is_corrected_is_decided_again(self):
        for corrected in (entry(id="P-001"), entry(id="P-001", what="Better words"),
                          entry(id="P-001", evidence=["lib/cart.x:3"])):
            with self.subTest(corrected=corrected):
                self.join(entry(), name="first")
                self.join({"id": "P-001", "withdrawn": "it is only in a comment"})
                out = self.join(corrected)
                self.assertIn(
                    "corrected: P-001\nto cover again: none\n"
                    "to decide again: P-001 (was drop: not in the old app: it is only in a comment)\n", out,
                )
                back = self.entries()["P-001"]
                self.assertEqual((back["decision"], back["reason"]), (None, None))
                self.assertEqual(back["what"], corrected["what"])

    def test_what_is_no_longer_out_of_scope_is_decided_again(self):
        self.join(entry(out_of_scope="backend"), entry(what="Another", out_of_scope="backend"),
                  entry(what="A third", out_of_scope="backend"))
        self.done("--decide", "drop", "P-001", "--reason", "no server")
        self.done("--decide", "drop", "P-003", "--reason", "no server")
        out = self.join(entry(id="P-001"), entry(id="P-002", what="Another"),
                        entry(id="P-003", what="A third", out_of_scope="languages"))
        self.assertIn("to decide again: P-001 (was drop: no server)\n", out)
        self.assertEqual([e["decision"] for e in self.map()["entries"]], [None, None, "drop"])

    def test_a_drop_of_the_user_survives_a_correction(self):
        self.join(entry())
        self.done("--decide", "drop", "P-001", "--reason", "nobody uses it")
        self.assertIn("to decide again: none", self.join(entry(id="P-001", what="Better words", doubt="Why?")))
        self.assertEqual(self.entries()["P-001"]["reason"], "nobody uses it")

    def test_a_join_shows_the_words_of_the_user_it_replaces(self):
        self.join(entry(), entry(what="Another"), entry(what="A third"), entry(what="A fourth"))
        for name in ("P-001", "P-002"):
            self.done("--decide", "change", name, "--reason", "the limit becomes 50")
        content = self.map()
        for index in (1, 2):
            content["entries"][index]["covered_by"] = ["SC-001"]
        self.write(self.repo, p.MAP, content)
        out = self.join(entry(id="P-001", doubt="Which limit?"), {"id": "P-002", "withdrawn": "gone"},
                        {"id": "P-003", "withdrawn": "gone"}, {"id": "P-004", "withdrawn": "gone"})
        self.assertIn("to decide again: P-001 (was change: the limit becomes 50)\n", out)
        self.assertIn(
            "withdrawn: P-002 (was change: the limit becomes 50; was covered by SC-001), "
            "P-003 (was covered by SC-001), P-004\n", out,
        )


class DecisionTest(PortCase):
    def setUp(self):
        super().setUp()
        self.started(
            entry(), entry(what="A doubt", doubt="Is it wanted?"),
            entry(what="Sync", out_of_scope="backend"), entry(what="Other", feature="other"),
        )

    def decisions(self):
        return [e["decision"] for e in self.map()["entries"]]

    def test_a_feature_leaves_its_doubts_and_what_is_out_of_scope(self):
        out = self.done("--decide", "keep", "cart")
        self.assertIn("to decide one by one: P-002, P-003", out)
        self.assertEqual(self.decisions(), ["keep", None, None, None])

    def test_a_dropped_feature_is_dropped_whole(self):
        self.refused("--decide", "drop", "cart", says="needs a --reason")
        self.done("--decide", "drop", "cart", "--reason", "nobody uses it")
        self.assertEqual(self.decisions(), ["drop", "drop", "drop", None])

    def test_a_doubt_is_closed_by_an_answer(self):
        self.refused("--decide", "keep", "P-002", says="the user's answer")
        self.done("--decide", "keep", "P-002", "--reason", "Yes, as it is")
        self.assertEqual(self.entries()["P-002"]["reason"], "Yes, as it is")

    def test_what_is_out_of_scope_can_only_be_dropped(self):
        self.refused("--decide", "keep", "P-003", says="can only be dropped")
        self.refused("--decide", "change", "P-003", "--reason", "x", says="can only be dropped")
        self.done("--decide", "drop", "P-003", "--reason", "no backend")

    def test_a_replaced_decision_is_named(self):
        self.done("--decide", "drop", "P-001", "--reason", "old")
        self.assertIn("replaced: P-001 (was drop: old)", self.done("--decide", "keep", "P-001"))
        self.assertEqual(self.entries()["P-001"]["decision"], "keep")

    def test_a_replaced_reason_is_always_shown(self):
        self.done("--decide", "change", "P-001", "--reason", "A")
        self.assertIn("replaced: P-001 (was change: A)", self.done("--decide", "change", "P-001", "--reason", "B"))
        self.assertEqual(self.entries()["P-001"]["reason"], "B")
        self.assertNotIn("replaced", self.done("--decide", "change", "P-001", "--reason", "B"))

    def test_a_feature_leaves_what_was_decided_before(self):
        self.done("--decide", "drop", "P-001", "--reason", "old")
        out = self.done("--decide", "keep", "cart")
        self.assertIn("already decided, left as they are: P-001 (drop: old)", out)
        self.assertEqual(self.decisions(), ["drop", None, None, None])

    def test_a_change_with_its_reason_survives_a_feature_keep(self):
        self.done("--decide", "change", "P-001", "--reason", "as a list")
        self.done("--decide", "keep", "cart")
        self.assertEqual(self.entries()["P-001"], dict(self.entries()["P-001"], decision="change", reason="as a list"))

    def test_a_withdrawn_entry_stays_dropped(self):
        self.decided("P-001", "drop", "not in the old app: gone")
        self.done("--decide", "keep", "cart")
        self.assertEqual(self.entries()["P-001"]["decision"], "drop")
        self.assertEqual(self.entries()["P-001"]["reason"], "not in the old app: gone")

    def test_a_change_says_what_it_becomes(self):
        self.refused("--decide", "change", "P-001", says="needs a --reason")

    def test_unknown_names_are_refused(self):
        self.refused("--decide", "keep", "nothing", says="neither an entry nor a feature")
        self.refused("--decide", "maybe", "cart", says="--decide needs")
        self.refused("--order", "nothing", says="not a feature of the map")

    def test_the_order_of_the_features_is_kept(self):
        self.done("--order", "other")
        self.assertEqual(p.features_of(p.load_map(self.repo)), ["other", "cart"])

    def test_entries_are_shown_in_full(self):
        out = self.done("--show", "P-002", "other")
        self.assertIn("P-002 cart, rule, to decide: A doubt\n  evidence: lib/cart.x:2-4\n  doubt: Is it wanted?", out)
        self.assertIn("P-004 other", out)

    def test_before_the_app_exists_the_decisions_are_what_is_open(self):
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("- cart: P-001, P-002 (doubt), P-003 (out of scope)", out)
        self.assertIn("the app is not created yet", out)
        self.refused("--cover", "P-001", "SC-001", says="not created yet")

    def test_a_map_broken_by_hand_says_where(self):
        content = self.map()
        content["entries"][2]["decision"] = "keep"
        content["entries"][3]["id"] = "P-001"
        self.write(self.repo, p.MAP, content)
        self.refused(says="P-003: it is out of scope")
        self.assertIn("P-001 is there twice", self.err)


class CoverageTest(PortCase):
    def setUp(self):
        super().setUp()
        self.started(
            entry(), entry(kind="screen", what="The cart"), entry(kind="brand", what="The main color"),
        )
        self.done("--decide", "keep", "cart")
        self.create_app()

    def cover(self):
        self.done("--cover", "P-001", "SC-002", "--cover", "P-002", "SC-002", "cart.full.light",
                  "--cover", "P-003", "colors.primary")

    def test_a_port_is_complete_when_everything_is_covered_green_and_approved(self):
        self.cover()
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("- cart, cart.full.light is to review on Command line: P-002", out)
        self.refused("--close", says="still open")
        self.approve()
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        self.assertIn("**Result: the port is complete**", out)
        self.assertIn("For information: SC-001", out)

    def test_an_entry_without_coverage_is_open(self):
        out = self.run_script()[1]
        self.assertIn("- cart, no scenario: P-001, P-002", out)
        self.assertIn("- cart, no token or asset: P-003", out)

    def test_a_screen_names_its_reference_where_the_app_has_any(self):
        self.done("--cover", "P-002", "SC-002")
        self.assertIn("- cart, no reference: P-002", self.run_script()[1])
        self.write(self.repo, "spec/features/F-001-cart.md", SPEC.replace("- Reference: cart.full.light\n", ""))
        (self.repo / "spec/ui/cart.md").unlink()
        self.assertNotIn("no reference", self.run_script()[1])

    def test_what_does_not_exist_covers_nothing(self):
        for target, name in (("P-001", "SC-009"), ("P-001", "cart.empty.dark"), ("P-001", "colors.primary"),
                             ("P-003", "colors.accent"), ("P-003", "spec/brand/assets/logo.png")):
            self.refused("--cover", target, name, says="%s does not exist" % name)
        self.write(self.repo, "spec/brand/assets/logo.png", GREY)
        self.done("--cover", "P-003", "spec/brand/assets/logo.png")
        (self.repo / "spec/brand/assets/logo.png").unlink()
        self.assertIn("spec/brand/assets/logo.png does not exist", self.run_script()[1])

    def test_a_token_named_like_a_reference_is_a_token(self):
        self.done("--cover", "P-003", "colors.primary.light")

    def test_a_scenario_that_is_not_green_keeps_the_port_open(self):
        self.cover()
        self.create_app(passing=False)
        self.approve()
        self.assertIn("SC-002 is fail on Command line: P-001", self.run_script()[1])

    def test_a_new_decision_uncovers(self):
        self.cover()
        out = self.done("--decide", "change", "P-001", "P-002", "--reason", "as a list")
        self.assertEqual(out, (
            "change: P-001, P-002\nreplaced: P-001 (was keep), P-002 (was keep)\nto cover again: P-001, P-002\n"
        ))
        self.assertEqual([e["covered_by"] for e in self.map()["entries"]], [[], [], ["colors.primary"]])
        self.assertIn("- cart, no scenario: P-001, P-002", self.run_script()[1])

    def test_a_new_reason_uncovers_and_the_same_one_does_not(self):
        self.done("--decide", "keep", "P-001", "--reason", "A")
        self.cover()
        self.assertNotIn("to cover again", self.done("--decide", "keep", "P-001", "--reason", "A"))
        self.assertEqual(self.entries()["P-001"]["covered_by"], ["SC-002"])
        self.assertIn("to cover again: P-001\n", self.done("--decide", "keep", "P-001", "--reason", "B"))
        self.assertEqual(self.entries()["P-001"]["covered_by"], [])

    def test_a_first_decision_uncovers_too(self):
        self.decided("P-001", None)
        self.cover()
        out = self.done("--decide", "keep", "cart")
        self.assertIn("to cover again: P-001\n", out)
        self.assertEqual(self.entries()["P-002"]["covered_by"], ["SC-002", "cart.full.light"])

    def test_a_covered_entry_that_is_dropped_lets_go_and_has_nothing_to_cover(self):
        self.cover()
        out = self.done("--decide", "drop", "P-001", "--reason", "old")
        self.assertEqual(out, "drop: P-001\nreplaced: P-001 (was keep; was covered by SC-002)\n")
        self.assertEqual(self.entries()["P-001"]["covered_by"], [])
        self.assertIn("For information: SC-001", self.run_script()[1])

    def test_a_dropped_entry_needs_no_coverage(self):
        self.done("--decide", "drop", "P-001", "--reason", "old")
        self.assertNotIn("P-001", self.run_script()[1])

    def test_a_closed_port_is_a_record(self):
        self.cover()
        self.approve()
        self.done("--close")
        (self.repo / "spec/ui/cart.md").unlink()
        self.old.rename(self.old.with_name("gone"))
        self.assertIn("The port was closed on", self.done())
        self.refused("--decide", "drop", "cart", "--reason", "x", says="its map is a record")
        self.refused("--unignore", "art/**", says="its map is a record")
        self.assertIn("P-001", self.done("--show", "P-001"))

    def test_an_app_repository_that_is_broken_is_named(self):
        self.write(self.repo, "spec/features/F-002-x.md", "### SC-002 Again\n")
        self.refused(says="SC-002 is defined twice")


    def test_a_brand_entry_takes_a_token_or_an_asset_only(self):
        self.write(self.repo, "spec/brand/tokens.json", {
            "colors": {"primary": {"light": "#112233", "dark": "#445566"}},
            "text": {"title": {"size": "24"}},
            "radius": 8,
        })
        for name in ("colors.primary", "text.title", "radius"):
            self.done("--cover", "P-003", name)
        self.refused("--cover", "P-003", "colors", says="is not a token or an asset")
        self.refused("--cover", "P-003", "SC-002", says="is not a token or an asset")

    def test_a_brand_entry_is_not_covered_by_a_reference(self):
        self.refused("--cover", "P-003", "cart.full.light", says="is not a token or an asset")

    def test_close_waits_for_every_scenario_the_matrix_has(self):
        self.cover()
        self.approve()
        self.write(self.repo, "spec/features/F-002-other.md", "### SC-003 Another\n- Then: `x` is shown\n")
        self.write(self.repo, "cli/tests/b.py", "def test_SC003_c():\n    pass\n")
        self.write(
            self.repo, "cli/build/results/r.xml",
            '<testsuite><testcase name="test_SC001_a"/><testcase name="test_SC002_b"/>'
            '<testcase name="test_SC003_c"><failure/></testcase></testsuite>',
        )
        self.assertEqual(self.run_script()[0], 0)
        self.refused("--close", says="not all green")

    def test_close_waits_for_every_look_the_matrix_names_no_entry_for(self):
        self.cover()
        self.approve()
        self.write(self.repo, "spec/ui/cart.md", LAYOUT + "| `cart.other.light` | all | 393 x 852 | captured |\n")
        self.write(self.repo, "spec/ui/cart/other.light.png", GREY)
        self.write(self.repo, "cli/build/captures/cart.other.light.png", GREY)
        self.assertEqual(self.run_script()[0], 0)
        self.refused("--close", says="not all approved")


class CompletionTest(PortCase):
    """A port whose entries are all covered, green and approved, read with git and without it."""

    def setUp(self):
        super().setUp()
        self.write(self.old, "lib/other.x", "one\n")
        self.old_in_git()
        self.setup_port()

    def setup_port(self):
        self.started(
            entry(), entry(kind="screen", what="The cart", evidence=["lib/other.x:1"]),
            entry(kind="brand", what="The main color"),
        )
        self.done("--decide", "keep", "cart")
        self.create_app()
        self.done("--cover", "P-001", "SC-002", "--cover", "P-002", "SC-002", "cart.full.light",
                  "--cover", "P-003", "colors.primary")
        self.approve()

    def test_git_that_cannot_tell_keeps_the_port_open(self):
        self.assertEqual(self.run_script()[0], 0)
        path = os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", path)
        os.environ["PATH"] = ""
        code, out = self.run_script()
        self.assertEqual(code, 1, out)
        self.assertIn(
            "## Changes to the old app\nNot checked: git cannot compare the old app with the commit it was read at.",
            out,
        )
        self.refused("--close", says="still open")

    def test_without_git_the_port_completes_and_says_so(self):
        self.old, self.repo = self.old.with_name("plain"), self.repo.with_name("plain-new")
        self.write(self.old, "lib/cart.x", CART)
        self.write(self.old, "lib/other.x", "one\n")
        self.write(self.old, "art/logo.png", GREY)
        self.repo.mkdir()
        self.setup_port()
        code, out = self.run_script()
        self.assertEqual(code, 0, out)
        self.assertIn(
            "Not checked: git does not follow the old app, so a later change cannot be seen.", out,
        )
        self.done("--close")

    def test_a_deleted_cited_file_keeps_the_port_open_until_it_is_pinned(self):
        (self.old / "lib/other.x").unlink()
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("- lib/other.x: P-002", out)
        self.assertNotIn("Not checked: the folder", out)
        self.done("--pin")
        self.assertEqual(self.run_script()[0], 0)


class OldAppTest(PortCase):
    def test_without_a_port_there_is_nothing_to_check(self):
        self.refused(says="no port was started here")

    def test_the_folder_can_move_without_reading_again(self):
        self.old_in_git()
        self.started(entry())
        before = self.map()
        moved = self.old.with_name("moved")
        self.old.rename(moved)
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("the old app is not on this machine", out)
        self.done("--source", str(moved))
        self.assertEqual(self.map(), before)

    def test_a_file_changed_after_the_reading_is_open_until_it_is_pinned(self):
        self.old_in_git()
        self.started(entry())
        self.write(self.old, "lib/cart.x", CART + "\n// more\n")
        out = self.run_script()[1]
        self.assertIn("## Changed in the old app after it was read\n- lib/cart.x: P-001", out)
        self.done("--pin")
        self.assertNotIn("Changed in the old app", self.run_script()[1])

    def test_it_works_where_git_does_not_start(self):
        self.old_in_git()
        self.started(entry())
        path = os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", path)
        os.environ["PATH"] = ""
        self.assertEqual(self.run_script()[0], 1, self.err)

    def test_a_file_nobody_accounted_for_keeps_the_port_open(self):
        self.done("--source", str(self.old))
        self.join(entry())
        self.assertIn("## Files nobody accounted for\n1: art/logo.png", self.run_script()[1])
        self.join(ignored=[{"path": "art/", "reason": "the store page"}])
        out = self.run_script()[1]
        self.assertNotIn("Files nobody accounted for", out)
        self.assertIn("- `art/`, 1 files: the store page", out)

    def test_a_file_edited_again_after_the_reading_is_reported(self):
        self.old_in_git()
        self.write(self.old, "lib/new.x", "one\n")
        self.started(entry())
        self.write(self.old, "lib/new.x", "two\n")
        self.assertIn("## Changed in the old app after it was read\n- lib/new.x: no entry", self.run_script()[1])

    def test_a_file_committed_as_it_was_read_is_not_reported(self):
        self.old_in_git()
        self.write(self.old, "lib/new.x", "one\n")
        self.started(entry())
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "more")
        self.assertNotIn("Changed in the old app", self.run_script()[1])

    def test_a_file_put_back_as_it_was_at_the_commit_is_reported(self):
        self.old_in_git()
        self.write(self.old, "lib/cart.x", CART + "\n// more\n")
        self.started(entry())
        self.write(self.old, "lib/cart.x", CART)
        self.assertIn("## Changed in the old app after it was read\n- lib/cart.x: P-001", self.run_script()[1])

    def test_a_folder_with_no_file_does_not_complete_the_port(self):
        self.started(entry())
        (self.old / "lib/cart.x").unlink()
        (self.old / "art/logo.png").unlink()
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("## Files of the old app\nNot checked: the folder is empty. Say where the old app is with --source.", out)
        self.refused("--close", says="the folder of the old app is empty")

    def test_a_folder_holding_none_of_the_cited_files_is_not_the_old_app(self):
        self.started(entry())
        (self.old / "lib/cart.x").unlink()
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn(
            "Not checked: the folder holds no file the entries cite. Say where the old app is with --source.", out,
        )
        self.refused("--close", says="the folder of the old app holds no file the entries cite")

    def test_a_cited_file_git_lists_as_gone_is_named_once(self):
        self.old_in_git()
        self.started(entry())
        (self.old / "lib/cart.x").unlink()
        out = self.run_script()[1]
        self.assertIn("## Changed in the old app after it was read\n- lib/cart.x: P-001", out)
        self.assertIn("## Files of the old app\nNot checked: the folder holds no file the entries cite.", out)
        self.assertEqual(out.count("lib/cart.x"), 1)

    def test_a_file_cited_only_by_a_withdrawn_entry_is_unaccounted_for(self):
        self.write(self.old, "lib/extra.x", "one\n")
        self.started(entry(), entry(what="Gone", evidence=["lib/extra.x:1"]))
        self.assertNotIn("lib/extra.x", self.run_script()[1])
        self.decided("P-002", "drop", "not in the old app: gone")
        self.assertIn("## Files nobody accounted for\n1: lib/extra.x", self.run_script()[1])

    def test_a_map_that_holds_uncommitted_files_as_a_list_is_broken(self):
        self.started(entry())
        content = self.map()
        content["source"]["uncommitted"] = ["lib/new.x"]
        self.write(self.repo, p.MAP, content)
        self.refused(says="uncommitted")

    def test_a_map_without_entries_says_so(self):
        self.done("--source", str(self.old))
        code, out = self.run_script()
        self.assertEqual(code, 1)
        self.assertIn("## No entry yet", out)

    def test_patterns(self):
        for pattern, path, matches in (
            ("a/**", "a/b/c.x", True), ("a/", "a/b/c.x", True), ("a/*.x", "a/b/c.x", False),
            ("**/c.x", "a/b/c.x", True), ("**/c.x", "c.x", True), ("a.x", "abx", False), ("a", "a/b", False),
        ):
            self.assertEqual(bool(p.matcher(pattern).fullmatch(path)), matches, (pattern, path))


if __name__ == "__main__":
    unittest.main()
