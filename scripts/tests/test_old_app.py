from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import old_app as o  # noqa: E402


def put(folder, name, content):
    path = folder / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(content if isinstance(content, bytes) else content.encode("utf-8"))


def git_in(folder, *arguments):
    subprocess.run(
        ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"] + list(arguments),
        cwd=str(folder), check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


class OldAppTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.old = Path(folder.name).resolve()
        self.write("lib/cart.x", "one\ntwo\nthree\n")
        self.write("art/logo.png", b"\x89PNG\x00\xff")

    def write(self, name, content):
        put(self.old, name, content)

    def git(self, *arguments):
        git_in(self.old, *arguments)

    def commit(self, *names):
        self.git("init", "-q")
        self.git("add", *(names or ["-A"]))
        self.git("commit", "-q", "-m", "start")

    def larger_repository(self):
        """A repository whose root is not the old app: the old app is one of its folders."""
        outer = tempfile.TemporaryDirectory()
        self.addCleanup(outer.cleanup)
        root = Path(outer.name).resolve()
        git_in(root, "init", "-q")
        return root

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
        self.assertEqual(o.changed_since(self.old, commit), ["lib/cart.x", "lib/new.x"])
        self.assertEqual(o.uncommitted(self.old), ["lib/cart.x", "lib/new.x"])
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "next")
        self.assertEqual(o.changed_since(self.old, commit), ["lib/cart.x", "lib/new.x"])
        self.assertEqual(o.uncommitted(self.old), [])
        self.assertIsNone(o.changed_since(self.old, "0" * 40))

    def test_git_never_writes_to_the_old_app(self):
        self.commit()
        index = (self.old / ".git" / "index").read_bytes()
        os.utime(str(self.old / "lib" / "cart.x"), ns=(10 ** 18, 10 ** 18))
        commit = o.commit_of(self.old)
        self.assertEqual(o.uncommitted(self.old), [])
        self.assertEqual(o.changed_since(self.old, commit), [])
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x"])
        self.assertEqual((self.old / ".git" / "index").read_bytes(), index)

    def test_a_commit_is_a_hash_and_nothing_else(self):
        self.commit()
        commit = o.commit_of(self.old)
        output = self.old / "out.txt"
        self.assertIsNone(o.changed_since(self.old, "--output=%s" % output))
        self.assertFalse(output.exists())
        self.assertIsNone(o.changed_since(self.old, "lib"))
        self.assertIsNone(o.changed_since(self.old, "HEAD"))
        self.assertIsNone(o.changed_since(self.old, commit[:6]))
        self.assertEqual(o.changed_since(self.old, commit[:7]), [])

    def test_a_plain_folder_is_unknown(self):
        self.assertIsNone(o.commit_of(self.old))
        self.assertIsNone(o.uncommitted(self.old))
        self.assertIsNone(o.changed_since(self.old, "a" * 40))

    def test_a_repository_without_commits_knows_its_staged_files(self):
        self.git("init", "-q")
        self.git("add", "lib", "art")
        self.assertIsNone(o.commit_of(self.old))
        self.assertEqual(o.uncommitted(self.old), ["art/logo.png", "lib/cart.x"])
        self.assertIsNone(o.changed_since(self.old, "a" * 40))

    def test_a_folder_git_does_not_track_is_unknown(self):
        root = self.larger_repository()
        put(root, ".gitignore", "ignored/\n")
        put(root, "other/readme.x", "x\n")
        put(root, "ignored/cart.x", "one\n")
        put(root, "untracked/cart.x", "one\n")
        git_in(root, "add", ".gitignore", "other")
        git_in(root, "commit", "-q", "-m", "start")
        put(root, "untracked/cart.x", "two\n")
        commit = o.commit_of(root)
        self.assertRegex(commit, r"^[0-9a-f]{40}$")
        for folder in (root / "ignored", root / "untracked"):
            self.assertIsNone(o.commit_of(folder), folder.name)
            self.assertIsNone(o.uncommitted(folder), folder.name)
            self.assertIsNone(o.changed_since(folder, commit), folder.name)
            self.assertEqual(o.files_of(folder), ["cart.x"], folder.name)

    def test_names_are_relative_to_the_folder_given(self):
        root = self.larger_repository()
        put(root, "tracked/cart.x", "one\n")
        git_in(root, "add", "-A")
        git_in(root, "commit", "-q", "-m", "start")
        put(root, "tracked/cart.x", "two\n")
        put(root, "tracked/new.x", "new\n")
        folder = root / "tracked"
        self.assertEqual(o.uncommitted(folder), ["cart.x", "new.x"])
        self.assertEqual(o.changed_since(folder, o.commit_of(folder)), ["cart.x", "new.x"])

    def test_a_folder_whose_name_starts_with_a_space_is_named_as_it_is(self):
        root = self.larger_repository()
        put(root, " sp/a", "one\n")
        git_in(root, "add", "-A")
        git_in(root, "commit", "-q", "-m", "start")
        put(root, " sp/a", "two\n")
        self.assertEqual(o.uncommitted(root / " sp"), ["a"])

    def test_git_looks_at_the_folder_it_is_given(self):
        self.commit()
        expected = o.commit_of(self.old)
        other = self.larger_repository()
        put(other, "x.txt", "x\n")
        git_in(other, "add", "-A")
        git_in(other, "commit", "-q", "-m", "other")
        variables = {
            "GIT_DIR": str(other / ".git"),
            "GIT_WORK_TREE": str(other),
            "GIT_INDEX_FILE": str(other / ".git" / "index"),
            "GIT_PREFIX": "sub/",
        }
        with mock.patch.dict(os.environ, variables):
            self.assertEqual(o.commit_of(self.old), expected)
            self.assertEqual(o.uncommitted(self.old), [])
            self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x"])

    def test_without_git_nothing_is_known_and_nothing_breaks(self):
        self.commit()
        commit = o.commit_of(self.old)
        path = os.environ["PATH"]
        self.addCleanup(os.environ.__setitem__, "PATH", path)
        os.environ["PATH"] = ""
        self.assertIsNone(o.commit_of(self.old))
        self.assertIsNone(o.changed_since(self.old, commit))
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x"])

    def test_a_seal_sees_a_file_that_was_touched_and_not_what_git_does(self):
        self.commit()
        seal = o.seal_of(self.old)
        o.files_of(self.old), o.uncommitted(self.old), o.commit_of(self.old)
        self.write(".git/note", "x")
        self.assertEqual(o.seal_of(self.old), seal)
        self.write("lib/cart.x", "")
        self.assertNotEqual(o.seal_of(self.old), seal)

    def test_a_digest_tells_what_a_file_is_and_nothing_else(self):
        self.write("lib/cart.x", "one\n")
        digest = o.digest_of(self.old / "lib/cart.x")
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.write("lib/cart.x", "one\n")
        self.assertEqual(o.digest_of(self.old / "lib/cart.x"), digest)
        self.write("lib/cart.x", "two\n")
        self.assertNotEqual(o.digest_of(self.old / "lib/cart.x"), digest)
        self.assertIsNone(o.digest_of(self.old / "lib/missing.x"))
        self.assertIsNone(o.digest_of(self.old / "lib"))

    def test_lines_are_counted_in_bytes(self):
        self.write("lib/latin.x", b"caf\xe8\nsecond\n")
        self.write("lib/feed.x", b"one\x0ctwo\n")
        self.write("lib/open.x", b"one\ntwo")
        self.assertEqual(o.lines_in(self.old / "lib/latin.x"), 2)
        self.assertEqual(o.lines_in(self.old / "lib/feed.x"), 1)
        self.assertEqual(o.lines_in(self.old / "lib/open.x"), 2)
        self.assertIsNone(o.lines_in(self.old / "art/logo.png"))
        self.assertIn("has 2 lines", o.problem_of_citation(self.old, "lib/latin.x:3"))
        self.assertIn("needs a line", o.problem_of_citation(self.old, "lib/latin.x"))
        self.assertIsNone(o.problem_of_citation(self.old, "lib/latin.x:2"))
        self.assertIn("has 1 lines", o.problem_of_citation(self.old, "lib/feed.x:2"))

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

    def test_a_citation_is_one_place(self):
        for several in (
            "lib/cart.x:1,3", "lib/cart.x:1-2,2-3", "lib/cart.x:1, 3", "lib/cart.x:1 3", "lib/cart.x:1;3",
            "lib/none.x:34,41",
        ):
            self.assertEqual(
                o.problem_of_citation(self.old, several),
                "%s: one place per item, so write each on its own" % several,
            )
        self.write("lib/a,b.x", "one\n")
        self.assertIsNone(o.problem_of_citation(self.old, "lib/a,b.x:1"))
        self.assertIn("is not a file of the old app", o.problem_of_citation(self.old, "lib/c,d.x:1"))

    def test_a_wrong_citation_is_a_message_and_never_a_crash(self):
        for outside in ("../secret:1", "/etc/hosts:1", "", None, 3):
            self.assertIn(repr(outside), o.problem_of_citation(self.old, outside))
        self.assertIn("is not a file of the old app", o.problem_of_citation(self.old, "a" * 5000))


if __name__ == "__main__":
    unittest.main()
