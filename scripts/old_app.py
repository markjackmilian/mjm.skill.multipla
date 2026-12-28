"""The folder of an old app, read and never written.

porting.py asks here which files the old app has, whether one changed, and whether a place
an entry cites exists. git is asked where there is one; everything works without it.
"""
from __future__ import annotations

import os
import re
import subprocess
from pathlib import Path
from typing import Dict, List, Optional, Tuple

# Evidence: a path in the old app, with a line or a range of lines.
CITATION = re.compile(r"(?P<path>.+?)(?::(?P<first>\d+)(?:-(?P<last>\d+))?)?")


def git(folder: Path, *arguments: str) -> Optional[List[str]]:
    """The names a git command lists, or None when git does not answer. It writes nothing."""
    try:
        run = subprocess.run(
            ["git", "-c", "core.fsmonitor=false"] + list(arguments),
            cwd=str(folder),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=dict(os.environ, GIT_OPTIONAL_LOCKS="0"),
        )
    except OSError:
        return None
    if run.returncode != 0:
        return None
    return [os.fsdecode(name) for name in run.stdout.split(b"\0") if name]


def commit_of(old: Path) -> Optional[str]:
    found = git(old, "rev-parse", "HEAD")
    return found[0].strip() if found else None


def uncommitted(old: Path) -> List[str]:
    changed = git(old, "diff", "--name-only", "--no-renames", "--relative", "-z", "HEAD") or []
    new = git(old, "ls-files", "-z", "--others", "--exclude-standard") or []
    return sorted(set(changed + new))


def files_of(old: Path) -> List[str]:
    """The files of the old app: those git knows or would know, else all but hidden ones."""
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
    """The files that are not as they were at a commit, or None when git cannot tell."""
    return git(old, "diff", "--name-only", "--no-renames", "--relative", "-z", commit)


def lines_in(path: Path) -> Optional[int]:
    """How many lines a text file has, or None when it is not text."""
    try:
        return len(path.read_text(encoding="utf-8").splitlines())
    except UnicodeDecodeError:
        return None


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


def problem_of_citation(old: Path, citation: str) -> Optional[str]:
    path, first, last = parts_of(citation) or ("", None, None)
    if not (old / path).is_file():
        return "%s is not a file of the old app" % path
    count = lines_in(old / path)
    if count is None:
        return None  # A picture or a font has no lines.
    if first is None:
        return "%s needs a line" % path
    if not 1 <= first <= (last or first) <= count:
        return "%s has %d lines: %s" % (path, count, citation)
    return None
