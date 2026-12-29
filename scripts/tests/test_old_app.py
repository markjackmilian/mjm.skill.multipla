from __future__ import annotations

import hashlib
import os
import shutil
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


class OldAppCase(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.base = Path(folder.name).resolve()
        self.old = self.base / "old"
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


class OldAppTest(OldAppCase):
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
        digest = o.digest_of(self.old, "lib/cart.x")
        self.assertRegex(digest, r"^[0-9a-f]{64}$")
        self.write("lib/cart.x", "one\n")
        self.assertEqual(o.digest_of(self.old, "lib/cart.x"), digest)
        self.write("lib/cart.x", "two\n")
        self.assertNotEqual(o.digest_of(self.old, "lib/cart.x"), digest)
        for other in ("lib/missing.x", "lib", "a" * 5000, "a\0b"):
            self.assertIsNone(o.digest_of(self.old, other))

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

class NothingRunsTest(OldAppCase):
    """git runs no command the old app configures, and never uses the network."""

    def filtered(self, folder, name, **settings):
        """A committed file whose filter leaves a mark, then changed on disk in its time only."""
        put(folder, ".gitattributes", "*.x filter=%s\n" % name)
        put(folder, "cart.x", "one\n")
        git_in(folder, "init", "-q")
        git_in(folder, "add", "-A")
        git_in(folder, "commit", "-q", "-m", "start")
        for key, value in settings.items():
            git_in(folder, "config", "filter.%s.%s" % (name, key), value)
        os.utime(str(folder / "cart.x"), ns=(10 ** 18, 10 ** 18))

    def marks(self):
        return sorted(path.name for path in self.base.rglob("PWNED*"))

    def mark(self, name="PWNED"):
        return "touch '%s'; cat" % (self.base / name)

    def test_a_filter_of_the_old_app_never_runs(self):
        for number, (name, settings) in enumerate((
            ("evil", {"clean": self.mark()}),
            ("a=b", {"clean": self.mark()}),
            ("with.dots and spaces", {"clean": self.mark()}),
            ("evil", {"process": self.mark()}),
            ("evil", {"clean": self.mark(), "required": "true"}),
            ("evil", {"process": self.mark(), "clean": self.mark(), "smudge": self.mark(), "required": "true"}),
            ("evil", {"required": "true"}),
        )):
            with self.subTest(name=name, settings=sorted(settings)):
                folder = self.base / ("app%d" % number)
                self.filtered(folder, name, **settings)
                self.assertEqual(o.uncommitted(folder), [])
                self.assertEqual(o.changed_since(folder, o.commit_of(folder)), [])
                self.assertEqual(o.files_of(folder), [".gitattributes", "cart.x"])
                put(folder, "cart.x", "two\n")
                self.assertEqual(o.uncommitted(folder), ["cart.x"])
                self.assertEqual(self.marks(), [])

    def test_a_monitor_of_the_old_app_never_runs(self):
        self.commit()
        self.git("config", "core.fsmonitor", self.mark())
        self.assertEqual(o.uncommitted(self.old), [])
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x"])
        self.assertEqual(self.marks(), [])

    def test_the_configuration_the_caller_gives_git_does_not_leak_in(self):
        self.filtered(self.old, "evil", clean=self.mark())
        empty = self.base / "empty"
        empty.write_text("")
        for variables in (
            {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "filter.evil.clean", "GIT_CONFIG_VALUE_0": self.mark()},
            {"GIT_CONFIG_COUNT": "nonsense"},
            {"GIT_CONFIG_PARAMETERS": "'filter.evil.clean'='%s'" % self.mark().replace("'", "")},
            # git config would read this file alone, and see no filter.
            {"GIT_CONFIG": str(empty)},
        ):
            with self.subTest(sorted(variables)), mock.patch.dict(os.environ, variables):
                self.assertEqual(o.uncommitted(self.old), [])
                self.assertEqual(self.marks(), [])

    def test_a_filter_of_a_submodule_never_runs_and_its_changes_are_seen(self):
        inner = self.old / "shared" / "rules"
        self.filtered(inner, "evil", clean=self.mark(), required="true")
        self.commit()
        self.assertEqual(o.uncommitted(self.old), [])
        self.assertEqual(self.marks(), [])
        put(inner, "cart.x", "two\n")
        put(inner, "new.x", "new\n")
        expected = ["shared/rules/cart.x", "shared/rules/new.x"]
        self.assertEqual(o.uncommitted(self.old), expected)
        self.assertEqual(o.changed_since(self.old, o.commit_of(self.old)), expected)
        self.assertEqual(o.uncommitted(self.old / "shared"), ["rules/cart.x", "rules/new.x"])
        self.assertEqual(self.marks(), [])

    def test_a_submodule_that_moved_to_another_commit_is_listed(self):
        inner = self.old / "shared"
        self.filtered(inner, "none")
        self.commit()
        put(inner, "cart.x", "two\n")
        git_in(inner, "commit", "-q", "-a", "-m", "next")
        self.assertEqual(o.uncommitted(self.old), ["shared"])

    def test_a_submodule_is_looked_into_when_there_is_one(self):
        inner = self.old / "shared"
        self.filtered(inner, "none")
        self.commit()
        git_folder = inner / ".git"
        git_folder.rename(self.base / "kept")
        self.assertEqual(o.uncommitted(self.old), ["shared/cart.x"])
        self.assertEqual(o.changed_since(self.old, o.commit_of(self.old)), ["shared/cart.x"])
        self.assertIsNone(o.commit_of(inner))
        self.assertEqual(o.files_of(inner), ["cart.x"])
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x", "shared/cart.x"])
        for path in list(inner.iterdir()):
            path.unlink()
        self.assertEqual(o.uncommitted(self.old), [])
        inner.rmdir()
        self.assertIsNotNone(o.uncommitted(self.old))

    def test_a_repository_that_works_on_another_folder_says_nothing_of_this_one(self):
        """git would compare, and read, files that are not of the old app."""
        elsewhere = self.base / "elsewhere"
        put(elsewhere, "secret.x", "a secret\n")
        self.commit()
        self.git("config", "core.worktree", str(elsewhere))
        self.assertIsNone(o.commit_of(self.old))
        self.assertIsNone(o.uncommitted(self.old))
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x"])
        self.git("config", "core.worktree", str(self.old))
        self.assertEqual(o.uncommitted(self.old), [])
        self.assertEqual(o.uncommitted(self.old / "lib"), [])

    def test_a_folder_typed_in_another_case_is_the_same_folder(self):
        self.commit()
        typed = self.base / "OLD"
        if not typed.exists():
            self.skipTest("this file system tells OLD from old")
        self.assertEqual(o.commit_of(typed), o.commit_of(self.old))
        self.assertIsNotNone(o.commit_of(typed))
        self.assertEqual(o.uncommitted(typed), [])

    def test_a_repository_the_old_app_never_added_is_new_file_by_file(self):
        self.commit()
        inner = self.old / "shared"
        self.filtered(inner, "evil", clean=self.mark())
        self.assertEqual(o.uncommitted(self.old), ["shared/.gitattributes", "shared/cart.x"])
        self.assertEqual(self.marks(), [])

    def older_git(self, version):
        """A git that says another version, and hands everything else to the real one."""
        real = shutil.which("git")
        path = self.base / "bin" / "git"
        put(self.base, "bin/git", (
            "#!/bin/sh\nfor word; do [ \"$word\" = version ] && { %s; exit; }; done\nexec '%s' \"$@\"\n"
            % (version, real)
        ))
        path.chmod(0o755)
        return mock.patch.dict(os.environ, {"PATH": "%s%s%s" % (path.parent, os.pathsep, os.environ["PATH"])})

    def test_a_git_that_would_run_the_filter_all_the_same_is_not_asked(self):
        self.filtered(self.old / "app", "evil", clean=self.mark())
        put(self.old, "plain/cart.x", "one\n")
        git_in(self.old / "plain", "init", "-q")
        git_in(self.old / "plain", "add", "-A")
        for said, asked in (("echo git version 2.30.9", False), ("echo git version 1.40.0", False), ("echo", False),
                            ("exit 1", False), ("echo git version 2.31.0", True),
                            ("echo git version 3.0.rc1", True)):
            with self.subTest(said), self.older_git(said):
                self.assertEqual(o.uncommitted(self.old / "app"), [] if asked else None)
                # Without a filter there is nothing to run, whatever the version.
                self.assertEqual(o.uncommitted(self.old / "plain"), ["cart.x"])
                self.assertEqual(self.marks(), [])

    def test_a_partial_clone_is_read_without_fetching(self):
        origin = self.base / "origin"
        put(origin, "lib/cart.x", "one\n")
        git_in(origin, "init", "-q")
        git_in(origin, "config", "uploadpack.allowFilter", "true")
        git_in(origin, "config", "uploadpack.allowAnySHA1InWant", "true")
        git_in(origin, "add", "-A")
        git_in(origin, "commit", "-q", "-m", "start")
        first = o.commit_of(origin)
        put(origin, "lib/cart.x", "two\n")
        git_in(origin, "commit", "-q", "-a", "-m", "next")
        clone = self.base / "clone"
        git_in(self.base, "clone", "-q", "--filter=tree:0", "file://%s" % origin, str(clone))

        def objects():
            return sorted(path.relative_to(clone).as_posix() for path in (clone / ".git").rglob("*"))

        before = objects()
        with mock.patch.dict(os.environ, {"GIT_ALLOW_PROTOCOL": "file", "GIT_NO_LAZY_FETCH": "0"}):
            self.assertIsNone(o.changed_since(clone, first))
            self.assertEqual(o.uncommitted(clone), [])
            self.assertEqual(o.files_of(clone), ["lib/cart.x"])
        self.assertEqual(objects(), before)


class LinksTest(OldAppCase):
    """What a link leads to outside the old app is no part of it, and is never opened."""

    def setUp(self):
        super().setUp()
        put(self.base, "outside/secret.x", "a secret\n")
        self.outside = self.base / "outside"

    def link(self, name, target):
        (self.old / name).parent.mkdir(parents=True, exist_ok=True)
        os.symlink(str(target), str(self.old / name))

    def links(self):
        self.link("out.x", self.outside / "secret.x")
        self.link("up.x", "../outside/secret.x")
        self.link("folder", self.outside)
        self.link("inner.x", "lib/cart.x")
        self.link("inside", "lib")
        self.link("loop.x", "loop.x")
        self.link("gone.x", "nowhere")

    def test_the_files_do_not_hold_what_is_outside(self):
        self.links()
        expected = ["art/logo.png", "inner.x", "lib/cart.x"]
        self.assertEqual(o.files_of(self.old), expected)
        self.commit()
        self.assertEqual(o.files_of(self.old), expected)

    def test_a_place_outside_is_not_a_file_of_the_old_app(self):
        self.links()
        for name in ("out.x", "up.x", "folder/secret.x", "loop.x", "gone.x", "folder", "inside"):
            self.assertFalse(o.present(self.old, name), name)
            self.assertIn("is not a file of the old app", o.problem_of_citation(self.old, name + ":1"))
        for name in ("inner.x", "inside/cart.x"):
            self.assertTrue(o.present(self.old, name), name)
            self.assertIsNone(o.problem_of_citation(self.old, name + ":3"))

    def test_a_tracked_folder_that_became_a_link_leads_nowhere(self):
        self.commit()
        put(self.outside, "cart.x", "a secret\n")
        shutil.rmtree(str(self.old / "lib"))
        self.link("lib", self.outside)
        self.assertEqual(o.files_of(self.old), ["art/logo.png"])
        self.assertEqual(o.uncommitted(self.old), ["lib", "lib/cart.x"])
        self.assertIsNone(o.digest_of(self.old, "lib/cart.x"))

    def test_a_submodule_behind_a_link_is_not_looked_into(self):
        for name, folder in (("area/shared", self.old), ("shared", self.outside)):
            put(folder, name + "/cart.x", "one\n")
            git_in(folder / name, "init", "-q")
            git_in(folder / name, "add", "-A")
            git_in(folder / name, "commit", "-q", "-m", "start")
        put(self.outside, "shared/cart.x", "two\n")
        self.commit()
        shutil.rmtree(str(self.old / "area"))
        self.link("area", self.outside)
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x"])
        self.assertNotIn("area/shared/cart.x", o.uncommitted(self.old))

    def test_a_link_inside_a_repository_inside_can_lead_to_the_old_app(self):
        self.write("shared/rules.x", "a rule\n")
        self.link("shared/cart.x", "../lib/cart.x")
        self.link("shared/out.x", self.outside / "secret.x")
        git_in(self.old / "shared", "init", "-q")
        self.commit("lib", "art")
        self.assertEqual(o.files_of(self.old), ["art/logo.png", "lib/cart.x", "shared/cart.x", "shared/rules.x"])

    def test_the_digest_of_a_link_is_that_of_its_text(self):
        self.links()
        for name, target in (("out.x", str(self.outside / "secret.x")), ("inner.x", "lib/cart.x"),
                             ("folder", str(self.outside)), ("loop.x", "loop.x"), ("gone.x", "nowhere")):
            self.assertEqual(o.digest_of(self.old, name), hashlib.sha256(target.encode("utf-8")).hexdigest(), name)
        before = o.digest_of(self.old, "out.x")
        put(self.outside, "secret.x", "another\n")
        self.assertEqual(o.digest_of(self.old, "out.x"), before)
        self.assertIsNone(o.digest_of(self.old, "folder/secret.x"))
        self.assertIsNone(o.digest_of(self.old, "loop.x/a"))


if __name__ == "__main__":
    unittest.main()
