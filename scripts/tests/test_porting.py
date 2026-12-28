from __future__ import annotations

import contextlib
import io
import json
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

    def git(self, *arguments):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(arguments),
            cwd=str(self.old), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    def old_in_git(self):
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "start")


class SourceTest(PortCase):
    def test_a_port_starts_from_a_folder_it_never_writes_to(self):
        before = p.old_app.seal_of(self.old)
        self.done("--source", str(self.old))
        self.done("--brief", "cart")
        self.assertEqual(p.old_app.seal_of(self.old), before)
        self.assertEqual((self.repo / p.SOURCE).read_text("utf-8").strip(), str(self.old))
        ignored = (self.repo / "port/.gitignore").read_text("utf-8").split()
        self.assertEqual(ignored, [".source", ".seal.json", ".brief/", "inventory/"])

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
        self.assertEqual(self.map()["source"]["uncommitted"], [])
        self.assertIsNone(self.map()["source"]["commit"])

    def test_when_git_cannot_tell_the_old_app_is_recorded_as_not_followed(self):
        self.old_in_git()
        self.write(self.old, "lib/new.x", "one\n")
        with mock.patch.object(p.old_app, "uncommitted", return_value=None):
            out = self.done("--source", str(self.old))
        self.assertIn("git does not follow this folder", out)
        source = self.map()["source"]
        self.assertEqual((source["commit"], source["uncommitted"]), (None, []))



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
        self.refused("--brief", "code", "nowhere", says="no file there")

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
        self.assertIn("to decide again: P-001", self.join(entry(id="P-001", doubt="Twice or once?")))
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


if __name__ == "__main__":
    unittest.main()
