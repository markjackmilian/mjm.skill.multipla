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
from typing import Dict, Iterable, Iterator, List, Optional, Tuple

# Evidence: a path in the old app, with a line or a range of lines.
CITATION = re.compile(r"(?P<path>.+?)(?::(?P<first>\d+)(?:-(?P<last>\d+))?)?")
# Several places of one file written as one citation, such as lib/cart.x:34,41.
SEVERAL = re.compile(r".+?:\d+(?:-\d+)?(?:[,; ]+\d+(?:-\d+)?)+")
# A commit, as a hash and nothing else: a name starting with "-" would be read as an option.
COMMIT = re.compile(r"[0-9a-f]{7,64}")
# Variables that would send git to another repository than the folder it is given, or give it
# another configuration than the files hold.
GIT_LOCAL = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX",
             "GIT_CONFIG", "GIT_CONFIG_PARAMETERS", "GIT_CONFIG_COUNT")
GIT_GIVEN = ("GIT_CONFIG_KEY_", "GIT_CONFIG_VALUE_")
# git takes no lock, fetches nothing, uses no protocol and asks for no password.
GIT_QUIET = {
    "GIT_OPTIONAL_LOCKS": "0", "GIT_NO_LAZY_FETCH": "1", "GIT_ALLOW_PROTOCOL": "", "GIT_TERMINAL_PROMPT": "0",
}
# The commands git runs on the bytes of a file, and whether it stops without them.
FILTERS = r"^filter\..*\.(clean|smudge|process|required)$"
NO_FILTER = (("clean", ""), ("smudge", ""), ("process", ""), ("required", "false"))
# The first git that reads configuration from the environment.
GIT_READS_ENVIRONMENT = (2, 31)


def run_git(
    folder: Path, arguments: Tuple[str, ...], settings: Iterable[Tuple[str, str]] = ()
) -> Optional[Tuple[int, List[str]]]:
    """The exit code of git and the names it lists, or None when git does not start."""
    env = {
        name: value for name, value in os.environ.items()
        if name not in GIT_LOCAL and not name.startswith(GIT_GIVEN)
    }
    env.update(GIT_QUIET)
    given = [("core.fsmonitor", "false")] + list(settings)
    env["GIT_CONFIG_COUNT"] = str(len(given))
    for number, (name, value) in enumerate(given):
        env["GIT_CONFIG_KEY_%d" % number], env["GIT_CONFIG_VALUE_%d" % number] = name, value
    try:
        run = subprocess.run(
            # With -c too: a git that reads no configuration from the environment would start the monitor.
            ["git", "-c", "core.fsmonitor=false"] + list(arguments),
            cwd=str(folder),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env=env,
        )
    except OSError:
        return None
    return run.returncode, [os.fsdecode(name) for name in run.stdout.split(b"\0") if name]


def filters_of(folder: Path) -> Optional[List[str]]:
    """The filters git is configured with, as filter.<name>, or None when git cannot say."""
    found = run_git(folder, ("config", "--name-only", "-z", "--get-regexp", FILTERS))
    if found is None or found[0] not in (0, 1):  # 1: there is none.
        return None
    return sorted({name.rpartition(".")[0] for name in found[1]})


def git(folder: Path, *arguments: str) -> Optional[List[str]]:
    """The names a git command lists, or None when git does not answer.

    It writes nothing, runs no command the old app configures and never uses the network. A
    filter is emptied through the environment: on the command line a name with "=" is cut there.
    """
    filters = filters_of(folder)
    if filters is None:
        return None
    settings = [("%s.%s" % (name, key), value) for name in filters for key, value in NO_FILTER]
    found = run_git(folder, arguments, settings)
    return found[1] if found is not None and found[0] == 0 else None


def runs_no_filter(folder: Path) -> bool:
    """Whether git can compare files here without running a filter: there is none, or it can be emptied."""
    filters = filters_of(folder)
    if not filters:
        return filters is not None
    said = " ".join(git(folder, "version") or [])
    version = re.search(r"(\d+)\.(\d+)", said)
    return version is not None and (int(version.group(1)), int(version.group(2))) >= GIT_READS_ENVIRONMENT


def inside(old: Path, name: str) -> bool:
    """Whether a path of the old app is still in its folder once every link is followed."""
    try:
        (old / name).resolve().relative_to(old.resolve())
    except (OSError, ValueError, RuntimeError):  # A name the system cannot hold, or links in a circle.
        return False
    return True


def folder_without_links(old: Path, name: str) -> bool:
    """Whether a name is a folder of the old app that no link leads to."""
    try:
        return (old / name).is_dir() and (old / name).resolve() == old.resolve() / name
    except (OSError, ValueError, RuntimeError):
        return False


def listed(old: Path, *options: str) -> Optional[List[str]]:
    """The names git ls-files gives in this folder, or None when git cannot say.

    In a submodule without a repository of its own git answers for the larger one, and gives the
    submodule itself, as ./ or ../: that is no name in this folder. A repository can also be told to
    work on another folder: what it says is not about this one.
    """
    top = git(old, "rev-parse", "--show-toplevel")
    here = old.resolve()
    try:
        # As folders and not as text: the same one can be written in another case.
        if not top or not any(os.path.samefile(top[0].rstrip("\n"), str(place)) for place in [here] + list(here.parents)):
            return None
    except OSError:
        return None
    names = git(old, "ls-files", "-z", *options)
    return names and [name for name in names if not name.startswith(("./", "../"))]


def tracks_any(old: Path) -> bool:
    """Whether git tracks a file of this folder. False when git cannot say."""
    return bool(listed(old))


def commit_of(old: Path) -> Optional[str]:
    """The commit the folder is at, or None when git tracks no file of it, or has no commit."""
    if not tracks_any(old):
        return None
    found = git(old, "rev-parse", "HEAD")
    return found[0].strip() if found else None


def submodules_of(old: Path) -> Optional[List[str]]:
    """The submodules that hold something, or None when git cannot tell. An empty one was never fetched."""
    tracked = git(old, "ls-files", "-z", "--stage")
    if tracked is None:
        return None
    names = {entry.partition("\t")[2] for entry in tracked if entry.startswith("160000 ")}
    return sorted(name for name in names if folder_without_links(old, name) and any((old / name).iterdir()))


def uncommitted(old: Path) -> Optional[List[str]]:
    """The files of the folder that differ from the last commit or are new, or None when git cannot tell.

    git looks into no submodule: it would run what that one configures. Each is asked here.
    """
    if not tracks_any(old) or not runs_no_filter(old):
        return None
    status = git(
        old, "status", "--porcelain", "-z", "--no-renames", "--untracked-files=all",
        "--ignore-submodules=dirty", "--", ".",
    )
    prefix, submodules = git(old, "rev-parse", "--show-prefix"), submodules_of(old)
    if status is None or prefix is None or submodules is None:
        return None
    # Status names start at the root of the repository: the folder's own prefix comes off.
    base = prefix[0].rstrip("\n") if prefix else ""
    names = set()
    for entry in status:
        name = entry[3:]
        name = name[len(base):] if name.startswith(base) else name
        if name.endswith("/") and folder_without_links(old, name):
            # A repository nobody added: git gives its folder, and every file of it is new.
            names.update(name + inner for inner in names_in(old / name))
        else:
            names.add(name)
    for submodule in submodules:
        if not os.path.lexists(str(old / submodule / ".git")):
            # Never fetched, and yet it holds something: git follows none of it.
            names.update("%s/%s" % (submodule, inner) for inner in names_in(old / submodule))
            continue
        within = uncommitted(old / submodule)
        if within is None:
            return None
        names.update("%s/%s" % (submodule, inner) for inner in within)
    return sorted(names)


def names_in(old: Path) -> Iterator[str]:
    """What may be a file of the old app, without looking at where a link leads."""
    known = listed(old, "--cached", "--others", "--exclude-standard")
    if known:
        for name in known:
            if folder_without_links(old, name):
                # A repository inside this one: git gives its folder and not its files.
                for inner in names_in(old / name):
                    yield name.rstrip("/") + "/" + inner
            else:
                yield name
        return
    for folder, folders, files in os.walk(str(old)):
        folders[:] = [name for name in folders if not name.startswith(".")]
        for name in files:
            if not name.startswith("."):
                yield (Path(folder) / name).relative_to(old).as_posix()


def files_of(old: Path) -> List[str]:
    """The files of the old app: those git knows or would know, else all but hidden ones.

    When git lists nothing the folder is walked: an old app that a larger repository ignores,
    or never added, still has files, and git's silence does not make them go away. A link that
    leads out of the old app is none of its files.
    """
    return sorted({name for name in names_in(old) if present(old, name)})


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
    """Whether a file of the old app is there. False for one a link leads to outside, and for a
    name the system cannot hold."""
    try:
        return inside(old, path) and (old / path).is_file()
    except (OSError, ValueError):  # A name too long for the system, or one with a NUL byte.
        return False


def digest_of(old: Path, name: str) -> Optional[str]:
    """The SHA-256 of a file of the old app in hexadecimal, or None when it is not one.

    A link is never followed: its digest is that of its text.
    """
    path, digest = old / name, hashlib.sha256()
    try:
        if not inside(old, os.path.dirname(name)):
            return None
        if path.is_symlink():
            digest.update(os.fsencode(os.readlink(str(path))))
            return digest.hexdigest()
        if not path.is_file():
            return None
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
