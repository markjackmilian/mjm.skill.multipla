"""The folder of an old app, read and never written.

porting.py asks here which files the old app has, whether one changed, and whether a place
an entry cites exists. git is asked where there is one; everything works without it.
"""
from __future__ import annotations

import hashlib
import os
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Evidence: a path in the old app, with a line or a range of lines.
CITATION = re.compile(r"(?P<path>.+?)(?::(?P<first>\d+)(?:-(?P<last>\d+))?)?")
# Several places of one file written as one citation, such as lib/cart.x:34,41.
SEVERAL = re.compile(r".+?:\d+(?:-\d+)?(?:[,; ]+\d+(?:-\d+)?)+")
# A commit, as a hash and nothing else: a name starting with "-" would be read as an option.
COMMIT = re.compile(r"[0-9a-f]{7,64}")
# Variables that would send git to another repository than the folder it is given.
GIT_LOCAL = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX")


def git(folder: Path, *arguments: str) -> Optional[List[str]]:
    """The names a git command lists, or None when git does not answer. It writes nothing."""
    env = {name: value for name, value in os.environ.items() if name not in GIT_LOCAL}
    env["GIT_OPTIONAL_LOCKS"] = "0"
    try:
        run = subprocess.run(
            ["git", "-c", "core.fsmonitor=false"] + list(arguments),
            cwd=str(folder),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
        )
    except OSError:
        return None
    if run.returncode != 0:
        return None
    return [os.fsdecode(name) for name in run.stdout.split(b"\0") if name]


def tracks_any(old: Path) -> bool:
    """Whether git tracks a file of this folder. False when git cannot say."""
    return bool(git(old, "ls-files", "-z"))


def commit_of(old: Path) -> Optional[str]:
    """The commit the folder is at, or None when git tracks no file of it, or has no commit."""
    if not tracks_any(old):
        return None
    found = git(old, "rev-parse", "HEAD")
    return found[0].strip() if found else None


def uncommitted(old: Path) -> Optional[List[str]]:
    """The files of the folder that differ from the last commit or are new, or None when git cannot tell."""
    if not tracks_any(old):
        return None
    listed = git(old, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all", "--", ".")
    prefix = git(old, "rev-parse", "--show-prefix")
    if listed is None or prefix is None:
        return None
    # Status names start at the root of the repository: the folder's own prefix comes off.
    base = prefix[0].rstrip("\n") if prefix else ""
    names = []
    for entry in listed:
        name = entry[3:]
        names.append(name[len(base):] if name.startswith(base) else name)
    return sorted(names)


def files_of(old: Path) -> List[str]:
    """The files of the old app: those git knows or would know, else all but hidden ones.

    When git lists nothing the folder is walked: an old app that a larger repository ignores,
    or never added, still has files, and git's silence does not make them go away.
    """
    listed = git(old, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
    names = set()
    if listed:
        for name in listed:
            path = old / name
            if path.is_dir() and not path.is_symlink():
                # A repository inside this one: git gives its folder and not its files.
                names.update(name.rstrip("/") + "/" + inner for inner in files_of(path))
            elif path.is_file():
                names.add(name)
        return sorted(names)
    for folder, folders, files in os.walk(str(old)):
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in files:
            if not name.startswith("."):
                names.add((Path(folder) / name).relative_to(old).as_posix())
    return sorted(names)


def seal_of(old: Path) -> Dict[str, List[int]]:
    """Size and time of every file, also those git ignores, to see whether one was touched."""
    seal = {}
    for folder, folders, files in os.walk(str(old)):
        folders[:] = [name for name in folders if name != ".git"]
        for name in files:
            path = Path(folder) / name
            try:
                stat = path.lstat()
            except OSError:
                continue
            seal[path.relative_to(old).as_posix()] = [stat.st_size, stat.st_mtime_ns]
    return seal


def changed_since(old: Path, commit: str) -> Optional[List[str]]:
    """The files that are not as they were at a commit, or None when git cannot tell.

    Tree against tree, and the uncommitted files: git never reads the index for it.
    """
    if not isinstance(commit, str) or not COMMIT.fullmatch(commit) or commit_of(old) is None:
        return None
    committed = git(old, "diff-tree", "-r", "--name-only", "--no-renames", "--relative", "-z", commit, "HEAD", "--")
    working = uncommitted(old)
    if committed is None or working is None:
        return None
    return sorted(set(committed) | set(working))


def lines_in(path: Path) -> Optional[int]:
    """How many lines a file has, counted in bytes, or None when it is not text.

    A file with a NUL byte is not text. A last line without a newline still counts.
    """
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if b"\0" in data:
        return None
    count = data.count(b"\n")
    if data and not data.endswith(b"\n"):
        count += 1
    return count


def parts_of(citation: object) -> Optional[Tuple[str, Optional[int], Optional[int]]]:
    match = CITATION.fullmatch(citation) if isinstance(citation, str) else None
    if not match:
        return None
    path = match.group("path")
    if path.startswith("/") or ".." in path.split("/"):
        return None
    first = int(match.group("first")) if match.group("first") else None
    last = int(match.group("last")) if match.group("last") else first
    return path, first, last


def present(old: Path, path: str) -> bool:
    """Whether a file of the old app is there. False for a name the system cannot hold."""
    try:
        return (old / path).is_file()
    except (OSError, ValueError):  # A name too long for the system, or one with a NUL byte.
        return False


def digest_of(path: Path) -> Optional[str]:
    """The SHA-256 of a file's bytes in hexadecimal, or None when it is not a file."""
    try:
        if not path.is_file():
            return None
        digest = hashlib.sha256()
        with open(str(path), "rb") as data:
            for block in iter(lambda: data.read(65536), b""):
                digest.update(block)
    except (OSError, ValueError):
        return None
    return digest.hexdigest()


def problem_of_citation(old: Path, citation: str) -> Optional[str]:
    parts = parts_of(citation)
    if parts is None:
        return "%r is not a citation: a path, then optionally :line or :first-last" % (citation,)
    path, first, last = parts
    if not present(old, path):
        if SEVERAL.fullmatch(citation):
            return "%s: one place per item, so write each on its own" % citation
        return "%s is not a file of the old app" % path
    count = lines_in(old / path)
    if count is None:
        return None  # A picture or a font has no lines.
    if first is None:
        return "%s needs a line" % path
    if not 1 <= first <= (last or first) <= count:
        return "%s has %d lines: %s" % (path, count, citation)
    return None
