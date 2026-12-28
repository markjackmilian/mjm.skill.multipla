from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import old_app as o  # noqa: E402


class OldAppTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.old = Path(folder.name).resolve()
        self.write("lib/cart.x", "one\ntwo\nthree\n")
        self.write("art/logo.png", b"\x89PNG\xff")

    def write(self, name, content):
        path = self.old / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))

    def git(self, *arguments):
        subprocess.run(
            ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(arguments),
            cwd=str(self.old), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )

    def commit(self, *names):
        self.git("init", "-q")
        self.git("add", *(names or ["-A"]))
        self.git("commit", "-q", "-m", "start")

    def test_the_files_come_from_git_or_from_the_folder(self):
        self.write(".gitignore", "out/\n")
        self.write("out/big.x", "built\n")
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x", "out/big.x"])
        self.commit()
        self.assertEqual(o.files_of(self.old), [".gitignore", "art/logo.png", "lib/cart.x"])

    def test_a_deleted_file_is_not_listed(self):
        self.commit()
        (self.old / "lib/cart.x").unlink()
        self.assertEqual(o.files_of(self.old), ["art/logo.png"])

    def test_the_files_of_a_repository_inside_are_not_lost(self):
        self.write("shared/rules.x", "a rule\n")
        subprocess.run(["git", "init", "-q", str(self.old / "shared")], check=True)
        self.commit("lib", "art")
        self.assertIn("shared/rules.x", o.files_of(self.old))

    def test_a_folder_inside_a_repository_lists_its_own_files(self):
        self.commit()
        self.assertEqual(o.files_of(self.old / "lib"), ["cart.x"])

    def test_what_changed_after_a_commit(self):
        self.commit()
        commit = o.commit_of(self.old)
        self.assertRegex(commit, r"^[0-9a-f]{40}$")
        self.assertEqual(o.changed_since(self.old, commit), [])
        self.write("lib/cart.x", "one\n")
        self.write("lib/new.x", "new\n")
        self.assertEqual(o.changed_since(self.old, commit), ["lib/cart.x"])
        self.assertEqual(o.uncommitted(self.old), ["lib/cart.x", "lib/new.x"])
        self.assertIsNone(o.changed_since(self.old, "0" * 40))

    def test_without_git_nothing_is_known_and_nothing_breaks(self):
        self.commit()
        path = os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", path)
        os.environ["PATH"] = ""
        self.assertIsNone(o.commit_of(self.old))
        self.assertIsNone(o.changed_since(self.old, "HEAD"))
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x"])

    def test_a_seal_sees_a_file_that_was_touched_and_not_what_git_does(self):
        self.commit()
        seal = o.seal_of(self.old)
        o.files_of(self.old), o.uncommitted(self.old), o.commit_of(self.old)
        self.write(".git/note", "x")
        self.assertEqual(o.seal_of(self.old), seal)
        self.write("lib/cart.x", "")
        self.assertNotEqual(o.seal_of(self.old), seal)

    def test_a_citation_names_a_place_that_exists(self):
        for good in ("lib/cart.x:1", "lib/cart.x:2-3", "art/logo.png"):
            self.assertIsNone(o.problem_of_citation(self.old, good), good)
        for wrong, why in (
            ("lib/none.x:1", "is not a file"), ("lib/cart.x", "needs a line"),
            ("lib/cart.x:4", "has 3 lines"), ("lib/cart.x:3-2", "has 3 lines"), ("lib/cart.x:0", "has 3 lines"),
        ):
            self.assertIn(why, o.problem_of_citation(self.old, wrong), wrong)
        for outside in ("../secret:1", "/etc/hosts:1", "lib/../../x:1", "", None, 3):
            self.assertIsNone(o.parts_of(outside), outside)


if __name__ == "__main__":
    unittest.main()
