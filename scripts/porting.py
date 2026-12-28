#!/usr/bin/env python3
"""The porting map: what an old app does, what the user decided, and what covers it.

port/map.json holds one entry per thing the old app does or shows. This script joins
what the reader found into the map, writes decisions and coverage, and says what is
still open. It reads the old app and never writes to it.

    porting.py [repo]                             what is still open
    porting.py [repo] --source <folder>           where the old app is on this machine
    porting.py [repo] --pin                       the old app was read as it is now
    porting.py [repo] --brief <name> [<folder or file>...]  what a reader needs, in port/.brief
    porting.py [repo] --untouched                 has the old app changed since the brief
    porting.py [repo] --join                      take in what the readers wrote
    porting.py [repo] --unignore <path or glob>...  read again what was left out
    porting.py [repo] --show <feature or P-nnn>...
    porting.py [repo] --decide <keep|change|drop> <feature or P-nnn>... [--reason <text>]
    porting.py [repo] --order <feature>...        the order the features are built in
    porting.py [repo] --cover <P-nnn> <what>...   scenarios and references, or tokens and assets
    porting.py [repo] --close                     the port is complete: the map is a record

Without options it exits with 0 when the port is complete or closed, 1 when something is
open, 2 when the map or the app repository is broken. An option exits with 0 once it is
done and with 2 when it was refused, and then nothing was written; --untouched exits with
1 when the old app changed.
"""
from __future__ import annotations

import argparse
import contextlib
import datetime
import json
import os
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Tuple

import old_app
import platforms as catalog
import traceability as trace
import visuals

PORT = "port"
MAP = PORT + "/map.json"
SOURCE = PORT + "/.source"
SEAL = PORT + "/.seal.json"
BRIEFS = PORT + "/.brief"
INVENTORY = PORT + "/inventory"
# The third is the name write_json gives the map until it is whole.
IGNORED_BY_GIT = ".source\n.seal.json\n.map.json.*.tmp\n.brief/\ninventory/\n"

KINDS = ("screen", "navigation", "rule", "data", "text", "brand", "device", "accessibility")
KEEP, CHANGE, DROP = "keep", "change", "drop"
DECISIONS = (KEEP, CHANGE, DROP)
# What a reader writes about an entry. The rest belongs to the user and to the port.
READ = ("kind", "feature", "what", "evidence", "differs_by_system", "doubt", "out_of_scope")
# What a reader's file may hold at the top, and what an entry in it may hold.
FILE_PARTS = ("entries", "ignored")
ENTRY_NAMES = frozenset(("id", "withdrawn") + READ)
WITHDRAWAL_NAMES = frozenset(("id", "withdrawn"))
# The reason an entry gets when a reader withdraws it.
WITHDRAWN_REASON = "not in the old app: "

ID = re.compile(r"P-\d{3,}")
FEATURE = re.compile(r"[a-z][a-z0-9-]*")
SCENARIO = re.compile(r"SC-\d{3}")
ASSETS = "spec/brand/assets/"
# How many files a list shows before it only counts them.
SHOWN = 40

PortError = catalog.RepositoryError


# The old app


def touched(repo: Path, old: Path) -> List[str]:
    """The files of the old app that are not as they were at the last brief."""
    before = read_json(repo / SEAL, SEAL)
    if before is None:
        raise PortError("there is no brief to compare the old app with: run --brief first")
    now = old_app.seal_of(old)
    return sorted(name for name in set(before) | set(now) if before.get(name) != now.get(name))


def where_is(repo: Path) -> Optional[Path]:
    """Where the old app is on this machine, or None when nobody said or it is not there."""
    path = repo / SOURCE
    if not path.is_file():
        return None
    old = Path(path.read_text(encoding="utf-8").strip())
    return old if old.is_dir() else None


def needed(repo: Path) -> Path:
    old = where_is(repo)
    if old is None:
        raise PortError("the old app is not on this machine: say where it is with --source")
    return old


# The map


def read_json(path: Path, name: str) -> Optional[dict]:
    if not path.is_file():
        return None
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (ValueError, RecursionError) as error:
        raise PortError("%s is not valid JSON: %s" % (name, error))
    if not isinstance(content, dict):
        raise PortError("%s does not contain a JSON object" % name)
    return content


def write_json(path: Path, content: dict) -> None:
    """Replace the file whole, or leave it as it was: the bytes are made first, then renamed."""
    try:
        data = (json.dumps(content, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    except UnicodeEncodeError as error:
        raise PortError("%s cannot be written as UTF-8: %s" % (path.name, error))
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(".%s.%d.tmp" % (path.name, os.getpid()))
    try:
        with open(str(temporary), "wb") as out:
            out.write(data)
        os.replace(str(temporary), str(path))
    except BaseException:
        with contextlib.suppress(OSError):
            temporary.unlink()
        raise


def text_or_none(value: object) -> bool:
    return value is None or (isinstance(value, str) and bool(value.strip()))


def problems_of_reading(entry: dict) -> List[str]:
    """What is wrong with the part of an entry a reader writes."""
    problems = []
    if entry.get("kind") not in KINDS:
        problems.append("kind must be one of %s: %r" % (", ".join(KINDS), entry.get("kind")))
    if not isinstance(entry.get("feature"), str) or not FEATURE.fullmatch(entry["feature"]):
        problems.append(
            "feature must be lowercase letters, digits and hyphens: %r" % (entry.get("feature"),)
        )
    if not isinstance(entry.get("what"), str) or not entry["what"].strip():
        problems.append("what must say what the old app does")
    evidence = entry.get("evidence")
    if not isinstance(evidence, list) or not evidence:
        problems.append("evidence must list at least one place, such as lib/cart.x:48-52")
    else:
        for citation in evidence:
            if old_app.parts_of(citation) is None:
                problems.append("evidence must be <path in the old app>:<line>: %r" % (citation,))
    for name in ("differs_by_system", "doubt", "out_of_scope"):
        if not text_or_none(entry.get(name)):
            problems.append("%s must be a text or null: %r" % (name, entry.get(name)))
    return problems


def problems_of_decision(entry: dict) -> List[str]:
    """What is wrong with the part of an entry the port writes."""
    problems = []
    decision, covered = entry.get("decision"), entry.get("covered_by", [])
    if decision is not None and decision not in DECISIONS:
        problems.append("decision must be one of %s: %r" % (", ".join(DECISIONS), decision))
    if not text_or_none(entry.get("reason")):
        problems.append("reason must be a text or null: %r" % (entry.get("reason"),))
    if decision in (CHANGE, DROP) and not entry.get("reason"):
        problems.append("%s needs a reason" % decision)
    if decision in (KEEP, CHANGE) and entry.get("out_of_scope"):
        problems.append("it is out of scope, so it can only be dropped")
    if not isinstance(covered, list) or not all(isinstance(name, str) for name in covered):
        problems.append("covered_by must be a list of names")
    return problems


def problems_of_exclusion(line: object) -> List[str]:
    if (
        isinstance(line, dict)
        and all(isinstance(line.get(name), str) and line[name].strip() for name in ("path", "reason"))
    ):
        return []
    return ["an ignored line needs a path and a reason: %r" % (line,)]


def recorded_ok(value: object) -> bool:
    """The uncommitted files at the reading: each path with its digest, or null for what was not a file."""
    return isinstance(value, dict) and all(
        isinstance(name, str) and (digest is None or isinstance(digest, str))
        for name, digest in value.items()
    )


def check_map(port: dict) -> None:
    problems = []
    source = port.get("source")
    if not isinstance(source, dict) or not isinstance(source.get("read_on"), str):
        problems.append("source must say when the old app was read")
    elif not text_or_none(source.get("commit")) or not recorded_ok(source.get("uncommitted", {})):
        problems.append(
            "source must hold a commit or null, and the uncommitted files as a map of path to digest or null"
        )
    if not text_or_none(port.get("closed")):
        problems.append("closed must be a date or null")
    for name in ("order", "ignored", "entries"):
        if not isinstance(port.get(name, []), list):
            raise PortError("%s: %s must be a list" % (MAP, name))
    for line in port.get("ignored", []):
        problems += problems_of_exclusion(line)
    seen = set()
    for index, entry in enumerate(port.get("entries", [])):
        if not isinstance(entry, dict) or not ID.fullmatch(str(entry.get("id"))):
            problems.append("entries[%d] has no ID such as P-012" % index)
            continue
        if entry["id"] in seen:
            problems.append("%s is there twice" % entry["id"])
        seen.add(entry["id"])
        for problem in problems_of_reading(entry) + problems_of_decision(entry):
            problems.append("%s: %s" % (entry["id"], problem))
    if problems:
        raise PortError("%s is broken:\n- %s" % (MAP, "\n- ".join(problems)))


def load_map(repo: Path) -> dict:
    port = read_json(repo / MAP, MAP)
    if port is None:
        raise PortError("%s not found in %s: no port was started here" % (MAP, repo))
    for name, default in (("closed", None), ("order", []), ("ignored", []), ("entries", [])):
        port.setdefault(name, default)
    check_map(port)
    return port


def save_map(repo: Path, port: dict) -> None:
    check_map(port)
    write_json(repo / MAP, port)


def today() -> str:
    return datetime.date.today().isoformat()


def shown(names: List[str]) -> str:
    text = ", ".join(names[:SHOWN])
    return text if len(names) <= SHOWN else "%s and %d more" % (text, len(names) - SHOWN)


def set_source(repo: Path, folder: str) -> List[str]:
    old = Path(folder).expanduser().resolve()
    if not old.is_dir():
        raise PortError("--source: %s is not a folder" % old)
    if old == repo or old in repo.parents or repo in old.parents:
        raise PortError(
            "--source: the old app and the new one need folders of their own, one not inside the"
            " other: %s and %s" % (old, repo)
        )
    base = repo / PORT
    base.mkdir(parents=True, exist_ok=True)
    (base / ".gitignore").write_text(IGNORED_BY_GIT, encoding="utf-8")
    (repo / SOURCE).write_text("%s\n" % old, encoding="utf-8")
    lines = ["old app: %s" % old]
    if not (repo / MAP).is_file():
        port = {"source": {}, "closed": None, "order": [], "ignored": [], "entries": []}
        lines += pin(repo, port, old)
    return lines


def pin(repo: Path, port: dict, old: Path) -> List[str]:
    """Record which state of the old app the entries describe."""
    commit = old_app.commit_of(old)
    pending = old_app.uncommitted(old) if commit else []
    if commit is None or pending is None:
        commit, pending = None, []
    recorded = {name: old_app.digest_of(old, name) for name in pending}
    port["source"] = {"commit": commit, "read_on": today(), "uncommitted": recorded}
    save_map(repo, port)
    if commit is None:
        return ["git does not follow this folder: later changes to the old app cannot be detected"]
    lines = ["commit: %s" % commit]
    if pending:
        lines.append("uncommitted changes: %s" % shown(pending))
    return lines


def changed_since_read(port: dict, listed: List[str], old: Path) -> List[str]:
    """Files of the old app that changed after it was read, from the names git lists.

    A file that was already uncommitted when the old app was read is judged by its digest
    then and now: one committed as it was read is no change, one put back as it was at the
    commit is.
    """
    recorded = port["source"].get("uncommitted", {})
    changed = [name for name in listed if name not in recorded]
    changed += [name for name, digest in recorded.items() if old_app.digest_of(old, name) != digest]
    return sorted(set(changed))


def files_at(files: List[str], words: List[str], old: Path) -> List[str]:
    """The files under the folders or at the paths the words give, or all of them without words."""
    chosen, unknown = set() if words else set(files), []
    for word in words:
        name = word.strip("/")
        found = files if name == "." else [
            path for path in files if path == name or path.startswith(name + "/")
        ]
        chosen.update(found)
        if not found:
            unknown.append(word)
    if unknown or not chosen:
        raise PortError("--brief: the old app has no file at: %s" % ", ".join(unknown or words or [str(old)]))
    return [path for path in files if path in chosen]


def brief(repo: Path, port: dict, name: str, words: List[str]) -> List[str]:
    """Write what a reader starts from, and remember how the old app was before it ran."""
    if not FEATURE.fullmatch(name):
        raise PortError("--brief: the name must be lowercase letters, digits and hyphens: %r" % name)
    old = needed(repo)
    files = files_at(old_app.files_of(old), words, old)
    # Without the withdrawn ones: a reader that finds such a thing writes it as new, and it is asked again.
    entries = [
        {key: entry.get(key) for key in ("id",) + READ}
        for entry in port["entries"] if entry["feature"] == name and not is_withdrawn(entry)
    ]
    path = "%s/%s.json" % (BRIEFS, name)
    write_json(repo / path, {"files": files, "entries": entries})
    write_json(repo / SEAL, old_app.seal_of(old))
    lines = sum(old_app.lines_in(old / file) or 0 for file in files)
    return ["brief: %s" % path, "%d files, %d lines, %d entries" % (len(files), lines, len(entries))]


def problem_of_text(value: object) -> Optional[str]:
    """A problem when a text in the reading cannot be written as UTF-8, such as a lone surrogate."""
    try:
        json.dumps(value, ensure_ascii=False).encode("utf-8")
    except (UnicodeEncodeError, RecursionError):
        return "a text cannot be written as UTF-8: it has a lone surrogate or is nested too deeply"
    return None


def problems_of_names(content: dict, allowed: frozenset, where: str) -> List[str]:
    return ["%s: unknown name %r" % (where, key) for key in content if key not in allowed]


def problems_of_file(content: dict, name: str) -> List[str]:
    """What is wrong with the top of a reader's file, before its entries are looked at."""
    problems = problems_of_names(content, frozenset(FILE_PARTS), name)
    if not any(part in content for part in FILE_PARTS):
        problems.append("%s: needs entries, ignored or both" % name)
    for part in FILE_PARTS:
        if not isinstance(content.setdefault(part, []), list):
            problems.append("%s: %s must be a list" % (name, part))
    return problems


def problems_of_withdrawal(entry: dict, where: str) -> List[str]:
    if entry.get("id") is None or not text_or_none(entry["withdrawn"]):
        return ["%s: an entry is withdrawn by its ID, with the reason" % where]
    return []


def problems_of_entry(entry: object, where: str, old: Path, known: Dict[str, dict]) -> List[str]:
    """What is wrong with one entry of a reader's file."""
    if not isinstance(entry, dict):
        return ["%s is not a JSON object" % where]
    withdrawn = entry.get("withdrawn") is not None
    problems = problems_of_names(entry, WITHDRAWAL_NAMES if withdrawn else ENTRY_NAMES, where)
    identity = entry.get("id")
    if identity is not None and not (isinstance(identity, str) and ID.fullmatch(identity)):
        problems.append("%s: id must be a string such as P-012: %r" % (where, identity))
    elif identity is not None and identity not in known:
        problems.append("%s: %r is not in the map" % (where, identity))
    problem = problem_of_text(entry)
    if problem is not None:
        problems.append("%s: %s" % (where, problem))
    if withdrawn:
        return problems + problems_of_withdrawal(entry, where)
    found = problems_of_reading(entry)
    if not found:
        cited = (old_app.problem_of_citation(old, citation) for citation in entry["evidence"])
        found = [problem for problem in cited if problem]
    return problems + ["%s: %s" % (where, problem) for problem in found]


def read_inventory(path: Path, name: str, old: Path, known: Dict[str, dict]) -> Tuple[dict, List[str]]:
    """One file of a reader, with everything that is wrong with it."""
    content = read_json(path, name) or {}
    problems = problems_of_file(content, name)
    if problems:
        return content, problems
    for line in content["ignored"]:
        problems += ["%s: %s" % (name, problem) for problem in problems_of_exclusion(line)]
        problem = problem_of_text(line)
        if problem is not None:
            problems.append("%s: an ignored line %s" % (name, problem))
    for index, entry in enumerate(content["entries"]):
        problems += problems_of_entry(entry, "%s: entries[%d]" % (name, index), old, known)
    return content, problems


def problems_of_repeats(content: dict, name: str, seen: set) -> List[str]:
    """An ID comes once per join: a correction or a withdrawal, from any file."""
    problems = []
    for index, entry in enumerate(content["entries"]):
        identity = entry.get("id") if isinstance(entry, dict) else None
        if not isinstance(identity, str):
            continue
        if identity in seen:
            problems.append("%s: entries[%d]: %s comes twice in one join" % (name, index, identity))
        seen.add(identity)
    return problems


def unignore(repo: Path, port: dict, patterns: List[str]) -> List[str]:
    """Take lines out of what was left out, so that their files show again."""
    patterns = list(dict.fromkeys(patterns))
    there = [line["path"] for line in port["ignored"]]
    unknown = [pattern for pattern in patterns if pattern not in there]
    if unknown:
        raise PortError(
            "--unignore: not left out: %s. Left out: %s" % (", ".join(unknown), ", ".join(there) or "nothing")
        )
    port["ignored"] = [line for line in port["ignored"] if line["path"] not in patterns]
    save_map(repo, port)
    return ["no longer left out: %s" % ", ".join(patterns)]


def is_withdrawn(entry: dict) -> bool:
    return entry.get("decision") == DROP and str(entry.get("reason") or "").startswith(WITHDRAWN_REASON)


def described(entry: dict) -> str:
    """What was decided, with its reason when there is one: drop: old."""
    return entry["decision"] + (": %s" % entry["reason"] if entry.get("reason") else "")


def as_it_was(entry: dict, covering: bool = False) -> str:
    """An entry about to change, with what it loses: P-001 (was keep; was covered by SC-001)."""
    had = []
    if entry.get("decision") is not None:
        had.append("was %s" % described(entry))
    if covering and entry.get("covered_by"):
        had.append("was covered by %s" % ", ".join(entry["covered_by"]))
    return entry["id"] + (" (%s)" % "; ".join(had) if had else "")


def reading_of(entry: dict) -> dict:
    return {name: entry.get(name) for name in READ}


@dataclass
class Joined:
    """What a join did to the entries, by ID."""

    added: List[str] = field(default_factory=list)
    corrected: List[str] = field(default_factory=list)
    uncovered: List[str] = field(default_factory=list)
    reopened: List[str] = field(default_factory=list)
    withdrawn: List[str] = field(default_factory=list)

    def lines(self) -> List[str]:
        return [
            "%s: %s" % (label, ", ".join(ids) or "none")
            for label, ids in (("added", self.added), ("corrected", self.corrected),
                               ("to cover again", self.uncovered), ("to decide again", self.reopened),
                               ("withdrawn", self.withdrawn))
        ]


def withdraw(entry: dict, why: str, joined: Joined) -> None:
    joined.withdrawn.append(as_it_was(entry, covering=True))
    # What covered it now stands for nothing the old app does: its scenarios show as named by no entry.
    entry.update(decision=DROP, reason="%s%s" % (WITHDRAWN_REASON, why), covered_by=[])


def add(port: dict, reading: dict, joined: Joined) -> None:
    if any(not is_withdrawn(entry) and reading_of(entry) == reading for entry in port["entries"]):
        return  # An interrupted join took it in already.
    number = max([int(entry["id"][2:]) for entry in port["entries"]] or [0]) + 1
    entry = dict({"id": "P-%03d" % number}, **reading)
    entry.update(decision=None, reason=None, covered_by=[])
    port["entries"].append(entry)
    joined.added.append(entry["id"])


def correct(entry: dict, reading: dict, joined: Joined) -> None:
    """Write a new reading on an entry, which reopens a decision that no longer answers it."""
    returns = is_withdrawn(entry)
    if reading_of(entry) == reading and not returns:
        return
    asks = reading["doubt"] is not None and reading["doubt"] != entry.get("doubt")
    leaves = reading["out_of_scope"] is not None and not entry.get("out_of_scope")
    # What was out of scope could only be dropped: that was no choice of the user's.
    enters = reading["out_of_scope"] is None and bool(entry.get("out_of_scope"))
    if entry.get("decision") is not None and (
        returns or enters or (entry["decision"] != DROP and (asks or leaves))
    ):
        joined.reopened.append(as_it_was(entry))
        entry.update(decision=None, reason=None)
    # What covered the entry covered what it said before. New lines alone change nothing.
    if entry.get("covered_by") and any(entry.get(name) != reading[name] for name in READ if name != "evidence"):
        entry["covered_by"] = []
        joined.uncovered.append(entry["id"])
    entry.update(reading)
    joined.corrected.append(entry["id"])


def join(repo: Path, port: dict) -> List[str]:
    """Take what the readers wrote into the map. All of it, or nothing."""
    old = needed(repo)
    paths = sorted((repo / INVENTORY).glob("*.json"))
    if not paths:
        raise PortError("%s holds nothing to join" % INVENTORY)
    changed = touched(repo, old)
    if changed:
        raise PortError("the old app changed while it was read: %s" % shown(changed))
    by_id = {entry["id"]: entry for entry in port["entries"]}
    contents, problems, seen = [], [], set()
    for path in paths:
        name = path.relative_to(repo).as_posix()
        content, wrong = read_inventory(path, name, old, by_id)
        contents.append(content)
        problems += wrong
        if not wrong:
            problems += problems_of_repeats(content, name, seen)
    if problems:
        raise PortError("nothing was joined:\n- %s" % "\n- ".join(problems))
    joined = Joined()
    for content in contents:
        for line in content["ignored"]:
            if line["path"] not in [known["path"] for known in port["ignored"]]:
                port["ignored"].append({"path": line["path"], "reason": line["reason"]})
        for raw in content["entries"]:
            if raw.get("withdrawn") is not None:
                withdraw(by_id[raw["id"]], raw["withdrawn"], joined)
            elif raw.get("id") is None:
                add(port, reading_of(raw), joined)
            else:
                correct(by_id[raw["id"]], reading_of(raw), joined)
    save_map(repo, port)
    for path in paths:
        path.unlink()
    return joined.lines()


def select(port: dict, target: str, option: str) -> List[dict]:
    found = [entry for entry in port["entries"] if target in (entry["id"], entry["feature"])]
    if not found:
        raise PortError("%s: %s is neither an entry nor a feature of the map" % (option, target))
    return found


def show(port: dict, targets: List[str]) -> List[str]:
    lines = []
    for target in targets:
        for entry in select(port, target, "--show"):
            lines.append(
                "%s %s, %s, %s: %s"
                % (entry["id"], entry["feature"], entry["kind"],
                   entry.get("decision") or "to decide", entry["what"])
            )
            lines.append("  evidence: %s" % ", ".join(entry["evidence"]))
            for name in ("differs_by_system", "doubt", "out_of_scope", "reason"):
                if entry.get(name):
                    lines.append("  %s: %s" % (name.replace("_", " "), entry[name]))
            if entry.get("covered_by"):
                lines.append("  covered by: %s" % ", ".join(entry["covered_by"]))
    return lines


# What the user decided


def features_of(port: dict) -> List[str]:
    """The features in the order they are built, then those nobody ordered yet."""
    present = []
    for entry in port["entries"]:
        if entry["feature"] not in present:
            present.append(entry["feature"])
    ordered = [name for name in port["order"] if name in present]
    return ordered + [name for name in present if name not in ordered]


def decide(repo: Path, port: dict, words: List[str], reason: Optional[str]) -> List[str]:
    """Write what the user decided on a feature or on single entries.

    A feature leaves what was decided before as it is. A single entry is always written. What
    covered an entry answered the decision it had, so a new one, or a new reason, uncovers it.
    """
    decision, targets = words[0], words[1:]
    if decision not in DECISIONS or not targets:
        raise PortError("--decide needs %s, then features or entries" % ", ".join(DECISIONS))
    reason = (reason or "").strip() or None
    if decision in (CHANGE, DROP) and reason is None:
        raise PortError("--decide %s needs a --reason" % decision)
    written, left, replaced, uncovered, kept = [], [], [], [], []
    for target in targets:
        single = bool(ID.fullmatch(target))
        for entry in select(port, target, "--decide"):
            if not single and entry.get("decision") is not None:
                kept.append("%s (%s)" % (entry["id"], described(entry)))
                continue
            stays_open = entry.get("doubt") or entry.get("out_of_scope")
            if decision != DROP and entry.get("out_of_scope") and single:
                raise PortError(
                    "--decide: %s is out of scope, so it can only be dropped" % entry["id"]
                )
            if decision == KEEP and entry.get("doubt") and single and reason is None:
                raise PortError(
                    "--decide: %s holds a doubt, so it needs the user's answer as --reason" % entry["id"]
                )
            if decision != DROP and stays_open and not single:
                left.append(entry["id"])
                continue
            if (entry.get("decision"), entry.get("reason")) != (decision, reason):
                # A dropped entry has nothing to cover again, so what covered it is named here.
                before = as_it_was(entry, covering=decision == DROP)
                if before != entry["id"]:
                    replaced.append(before)
                if entry.get("covered_by") and decision != DROP:
                    uncovered.append(entry["id"])
                entry["covered_by"] = []
            entry.update(decision=decision, reason=reason)
            written.append(entry["id"])
    save_map(repo, port)
    lines = ["%s: %s" % (decision, ", ".join(written) or "none")]
    if replaced:
        lines.append("replaced: %s" % ", ".join(replaced))
    if uncovered:
        lines.append("to cover again: %s" % ", ".join(uncovered))
    if kept:
        lines.append("already decided, left as they are: %s" % ", ".join(kept))
    if left:
        lines.append("to decide one by one: %s" % ", ".join(left))
    return lines


def set_order(repo: Path, port: dict, names: List[str]) -> List[str]:
    for name in names:
        if name not in features_of(port):
            raise PortError("--order: %s is not a feature of the map" % name)
    port["order"] = list(dict.fromkeys(names))
    save_map(repo, port)
    return ["order: %s" % ", ".join(features_of(port))]


# What covers an entry


@dataclass
class App:
    """What the new app has, as far as an entry can be covered by it."""

    repo: Path
    labels: Dict[str, str]
    # Scenario or reference -> platform key -> status.
    scenarios: Dict[str, Dict[str, str]]
    references: Dict[str, Dict[str, str]]
    tokens: dict
    # The scenarios are green on every platform, and every look is approved.
    aligned: bool
    approved: bool

    def has(self, entry: dict, name: str) -> bool:
        if entry["kind"] == "brand":
            return self.is_token_or_asset(name)
        if SCENARIO.fullmatch(name):
            return name in self.scenarios
        return name in self.references

    def is_token_or_asset(self, name: str) -> bool:
        if name.startswith(ASSETS):
            return ".." not in name.split("/") and (self.repo / name).is_file()
        parts = name.split(".")
        value: object = self.tokens
        for part in parts:
            if not isinstance(value, dict) or part not in value:
                return False
            value = value[part]
        # A name at the top whose value is an object is a group of tokens, not a token.
        return len(parts) > 1 or not isinstance(value, dict)

    def refusal(self, entry: dict, name: str) -> Optional[str]:
        """Why a name cannot cover the entry, or None when it can."""
        if self.has(entry, name):
            return None
        if entry["kind"] == "brand" and (name in self.scenarios or name in self.references or self.is_group(name)):
            return (
                "%s is not a token or an asset: a brand entry is covered by a token such as "
                "colors.primary or by a file under %s" % (name, ASSETS)
            )
        return "%s does not exist" % name

    def is_group(self, name: str) -> bool:
        return "." not in name and isinstance(self.tokens.get(name), dict)

    def behind(self, entry: dict, name: str) -> List[str]:
        """The platforms where a scenario is not green or a look is not approved."""
        if name in self.scenarios:
            cells, good = self.scenarios[name], (trace.PASS, trace.NOT_APPLICABLE)
        elif entry["kind"] != "brand" and name in self.references:
            cells, good = self.references[name], (visuals.APPROVED, visuals.NOT_APPLICABLE)
        else:
            return []
        return [
            "%s is %s on %s" % (name, status.replace("_", " "), self.labels[key])
            for key, status in cells.items() if status not in good
        ]


def read_app(repo: Path) -> Optional[App]:
    """The app repository, or None while it is not created yet."""
    if not (repo / "multipla.json").is_file() or not (repo / "spec" / "features").is_dir():
        return None
    matrix = trace.build_matrix(repo)
    looks = visuals.build_state(repo)
    references: Dict[str, Dict[str, str]] = {}
    for (name, key), cell in looks.cells.items():
        references.setdefault(name, {})[key] = cell.status
    return App(
        repo=repo,
        labels={platform.key: platform.label for platform in matrix.platforms},
        scenarios={scenario.id: dict(cells) for scenario, cells in matrix.rows},
        references=references,
        tokens=read_json(repo / visuals.TOKENS, visuals.TOKENS) or {},
        aligned=matrix.ok,
        approved=looks.ok,
    )


def lacks(entry: dict, app: App) -> List[str]:
    """Why an entry to port is not covered."""
    covered = entry.get("covered_by", [])
    refused = [reason for reason in (app.refusal(entry, name) for name in covered) if reason]
    if refused:
        return refused
    if entry["kind"] == "brand":
        return [] if covered else ["no token or asset"]
    if not any(SCENARIO.fullmatch(name) for name in covered):
        return ["no scenario"]
    if entry["kind"] == "screen" and app.references and all(map(SCENARIO.fullmatch, covered)):
        return ["no reference"]
    return []


def cover(repo: Path, port: dict, groups: List[List[str]]) -> List[str]:
    app = read_app(repo)
    if app is None:
        raise PortError("--cover: the app is not created yet")
    lines = []
    for words in groups:
        target, names = words[0], list(dict.fromkeys(words[1:]))
        if not ID.fullmatch(target):
            raise PortError("--cover: %s is not the ID of an entry" % target)
        (entry,) = select(port, target, "--cover")
        for name in names:
            reason = app.refusal(entry, name)
            if reason:
                raise PortError("--cover: %s: %s" % (target, reason))
        entry["covered_by"] = names
        lines.append("%s: %s" % (target, ", ".join(names) or "nothing"))
    save_map(repo, port)
    return lines


# What is open


def matcher(pattern: str) -> "re.Pattern[str]":
    """A path or a glob: ** stands for any folders, and a folder for all it holds."""
    if pattern.endswith("/"):
        pattern += "**"
    translated = ""
    for part in re.split(r"(\*\*/|\*\*|\*|\?)", pattern):
        translated += {"**/": "(?:.*/)?", "**": ".*", "*": "[^/]*", "?": "[^/]"}.get(
            part, re.escape(part)
        )
    return re.compile(translated)


@dataclass
class State:
    app_exists: bool
    entries: int = 0
    undecided: List[dict] = field(default_factory=list)
    # Each with the reasons.
    uncovered: List[Tuple[dict, List[str]]] = field(default_factory=list)
    behind: List[Tuple[dict, List[str]]] = field(default_factory=list)
    # None when the old app is not on this machine.
    unread: Optional[List[str]] = None
    # Pattern -> how many files it leaves out.
    excluded: Dict[str, int] = field(default_factory=dict)
    # Files of the old app that changed after it was read.
    changed: List[str] = field(default_factory=list)
    # git cannot compare the old app with the commit it was read at.
    unknown_changes: bool = False
    # git does not follow the old app, so a later change cannot be seen.
    unfollowed: bool = False
    # What is wrong with the folder of the old app: it "is empty", or "holds no file the entries cite".
    missing: Optional[str] = None
    unnamed: List[str] = field(default_factory=list)
    aligned: bool = False
    approved: bool = False

    def open_because(self) -> List[str]:
        """Why the port is open, in words. Empty when it is complete: the one place this is decided."""
        reasons = []
        if not self.app_exists:
            reasons.append("the app is not created yet")
        if not self.entries:
            reasons.append("the map holds no entry")
        if self.unread is None:
            reasons.append("the old app is not on this machine")
        if self.missing:
            reasons.append("the folder of the old app %s" % self.missing)
        if self.unknown_changes:
            reasons.append("git cannot compare the old app with its commit")
        if self.changed:
            reasons.append("the old app changed after it was read")
        if self.unread:
            reasons.append("files of the old app nobody accounted for")
        if self.undecided:
            reasons.append("entries without a decision")
        if self.uncovered:
            reasons.append("entries without coverage")
        if self.behind:
            reasons.append("covered entries not aligned yet")
        return reasons

    @property
    def complete(self) -> bool:
        return not self.open_because()


def build_state(repo: Path, port: dict) -> State:
    app = read_app(repo)
    state = State(app_exists=app is not None, entries=len(port["entries"]))
    for entry in port["entries"]:
        if entry.get("decision") is None:
            state.undecided.append(entry)
        elif entry["decision"] != DROP and app is not None:
            reasons = lacks(entry, app)
            if reasons:
                state.uncovered.append((entry, reasons))
                continue
            late = [reason for name in entry["covered_by"] for reason in app.behind(entry, name)]
            if late:
                state.behind.append((entry, late))
    if app is not None:
        named = {name for entry in port["entries"] for name in entry.get("covered_by", [])}
        state.unnamed = [name for name in app.scenarios if name not in named]
        state.aligned, state.approved = app.aligned, app.approved
    old = where_is(repo)
    if old is not None:
        read_old_app(state, port, old)
    return state


def read_old_app(state: State, port: dict, old: Path) -> None:
    """What the old app holds against the entries: its files, its changes, and the places cited."""
    # A withdrawn entry cites nothing that the old app still has to account for.
    cited = {
        parts[0] for entry in port["entries"] if not is_withdrawn(entry)
        for parts in map(old_app.parts_of, entry["evidence"]) if parts
    }
    files = old_app.files_of(old)
    patterns = [(line["path"], matcher(line["path"])) for line in port["ignored"]]
    state.excluded = {path: sum(1 for file in files if pattern.fullmatch(file)) for path, pattern in patterns}
    state.unread = [
        file for file in files
        if file not in cited and not any(pattern.fullmatch(file) for _, pattern in patterns)
    ]
    commit = port["source"].get("commit")
    if commit is None:
        state.unfollowed = True
    else:
        listed = old_app.changed_since(old, commit)
        if listed is None:
            state.unknown_changes = True
        else:
            state.changed = changed_since_read(port, listed, old)
    # Some cited files gone is no reason to stop: git lists a deleted file as changed until
    # --pin, and without git nobody can tell.
    if not files:
        state.missing = "is empty"
    elif cited and not any(old_app.present(old, path) for path in cited):
        state.missing = "holds no file the entries cite"


def by_feature(entries: Iterable[dict]) -> List[str]:
    groups: Dict[str, List[str]] = {}
    for entry in entries:
        name = entry["id"] + (" (doubt)" if entry.get("doubt") else "")
        name += " (out of scope)" if entry.get("out_of_scope") else ""
        groups.setdefault(entry["feature"], []).append(name)
    return ["- %s: %s" % (feature, ", ".join(names)) for feature, names in groups.items()]


def by_reason(pairs: Iterable[Tuple[dict, List[str]]]) -> List[str]:
    groups: Dict[str, List[str]] = {}
    for entry, reasons in pairs:
        key = "%s, %s" % (entry["feature"], "; ".join(reasons))
        groups.setdefault(key, []).append(entry["id"])
    return ["- %s: %s" % (key, ", ".join(ids)) for key, ids in groups.items()]


def render(repo: Path, port: dict, state: State) -> str:
    source = port["source"]
    read = "read on %s" % source["read_on"]
    if source.get("commit"):
        read += " at commit %s" % source["commit"][:12]
    order = ", ".join(features_of(port)) if port["order"] else "not set"
    lines = ["# Port", "", "Old app: %s, %s" % (where_is(repo) or "not on this machine", read),
             "Order: %s" % order, ""]
    if port["entries"]:
        lines += [
            "| Feature | Entries | Keep | Change | Drop | To decide | To cover | Not aligned |",
            "|---|---|---|---|---|---|---|---|",
        ]
    for feature in features_of(port):
        entries = [entry for entry in port["entries"] if entry["feature"] == feature]
        counts = [sum(1 for e in entries if e.get("decision") == wanted) for wanted in DECISIONS]
        counts.append(sum(1 for e in state.undecided if e["feature"] == feature))
        for pairs in (state.uncovered, state.behind):
            counts.append(sum(1 for e, _ in pairs if e["feature"] == feature))
        cells = [feature, str(len(entries))] + [str(count) for count in counts]
        lines.append("| " + " | ".join(cells) + " |")

    def section(title: str, body: List[str]) -> None:
        if body:
            lines.extend(["", "## " + title] + body)

    if not port["entries"]:
        section("No entry yet", ["The map holds no entry: the readers have not joined one."])
    section("Without a decision", by_feature(state.undecided))
    section("Without coverage", by_reason(state.uncovered))
    section("Covered, not aligned yet", by_reason(state.behind))
    if not state.app_exists:
        section("Coverage", ["Not checked: the app is not created yet."])
    if state.unread is None:
        section(
            "Files of the old app",
            ["Not checked: the old app is not on this machine. Say where it is with --source."],
        )
    elif state.missing:
        section(
            "Files of the old app",
            ["Not checked: the folder %s. Say where the old app is with --source." % state.missing],
        )
    if state.unread:
        section("Files nobody accounted for", ["%d: %s" % (len(state.unread), shown(state.unread))])
    if state.unknown_changes:
        section(
            "Changes to the old app",
            ["Not checked: git cannot compare the old app with the commit it was read at."
             " When it is as the entries say, record it with --pin."],
        )
    elif state.unfollowed:
        section(
            "Changes to the old app",
            ["Not checked: git does not follow the old app, so a later change cannot be seen."],
        )
    if state.changed:
        citing = {
            file: [
                entry["id"] for entry in port["entries"]
                if any(parts and parts[0] == file for parts in map(old_app.parts_of, entry["evidence"]))
            ]
            for file in state.changed
        }
        section(
            "Changed in the old app after it was read",
            ["- %s: %s" % (file, ", ".join(ids) or "no entry") for file, ids in citing.items()],
        )
    reasons = {line["path"]: line["reason"] for line in port["ignored"]}
    section(
        "Files left out",
        ["- `%s`, %d files: %s" % (path, count, reasons[path]) for path, count in state.excluded.items()],
    )
    if state.unnamed:
        section("Scenarios no entry names", ["For information: %s" % ", ".join(state.unnamed)])
    lines += ["", "**Result: the port is %s**" % ("complete" if state.complete else "open"), ""]
    return "\n".join(lines)


def close(repo: Path, port: dict) -> List[str]:
    state = build_state(repo, port)
    reasons = state.open_because()
    if reasons:
        raise PortError("--close: the port is still open (%s)" % "; ".join(reasons))
    waiting = []
    if not state.aligned:
        waiting.append("the scenarios are not all green")
    if not state.approved:
        waiting.append("the looks are not all approved")
    if waiting:
        raise PortError("--close: %s: traceability.py and visuals.py show which" % " and ".join(waiting))
    port["closed"] = today()
    save_map(repo, port)
    return ["closed on %s" % port["closed"]]


def act(repo: Path, args: argparse.Namespace) -> List[str]:
    """Do what one option asks, and say what was done."""
    port = load_map(repo) if (repo / MAP).is_file() or args.source is None else None
    if port is not None and port["closed"] and args.show is None:
        raise PortError("the port was closed on %s: its map is a record" % port["closed"])
    if args.source is not None:
        return set_source(repo, args.source)
    assert port is not None
    if args.pin:
        return pin(repo, port, needed(repo))
    if args.brief is not None:
        return brief(repo, port, args.brief[0], args.brief[1:])
    if args.join:
        return join(repo, port)
    if args.unignore is not None:
        return unignore(repo, port, args.unignore)
    if args.show is not None:
        return show(port, args.show)
    if args.decide is not None:
        return decide(repo, port, args.decide, args.reason)
    if args.order is not None:
        return set_order(repo, port, args.order)
    if args.cover:
        return cover(repo, port, args.cover)
    return close(repo, port)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="The port of an old app to a multipla app.")
    parser.add_argument(
        "repo", nargs="?", default=".", help="app repository (default: current directory)"
    )
    only = parser.add_mutually_exclusive_group()
    options = [
        only.add_argument("--source", metavar="FOLDER", help="where the old app is on this machine"),
        only.add_argument("--pin", action="store_true", help="the old app was read as it is now"),
        only.add_argument("--brief", nargs="+", metavar="NAME", help="write what a reader starts from"),
        only.add_argument("--untouched", action="store_true", help="is the old app as at the brief"),
        only.add_argument("--join", action="store_true", help="take in what the readers wrote"),
        only.add_argument("--unignore", nargs="+", metavar="PATTERN", help="read again what was left out"),
        only.add_argument("--show", nargs="+", metavar="ENTRY", help="print entries in full"),
        only.add_argument("--decide", nargs="+", metavar="DECISION", help="write what the user decided"),
        only.add_argument("--order", nargs="+", metavar="FEATURE", help="the order of the features"),
        only.add_argument(
            "--cover", nargs="+", action="append", default=[], metavar="ENTRY",
            help="what covers an entry now, in place of what covered it before",
        ),
        only.add_argument("--close", action="store_true", help="the port is complete"),
    ]
    parser.add_argument("--reason", help="why, for --decide")
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    try:
        if args.reason is not None and args.decide is None:
            raise PortError("--reason goes with --decide")
        if args.untouched:
            changed = touched(repo, needed(repo))
            print("changed: %s" % shown(changed) if changed else "the old app is as it was")
            return 1 if changed else 0
        if any(getattr(args, option.dest) != option.default for option in options):
            print("\n".join(act(repo, args)))
            return 0
        port = load_map(repo)
        if port["closed"]:
            print("The port was closed on %s." % port["closed"])
            return 0
        state = build_state(repo, port)
        print(render(repo, port, state))
    except (PortError, OSError) as error:
        print("porting: %s" % error, file=sys.stderr)
        return 2
    return 0 if state.complete else 1


if __name__ == "__main__":
    sys.exit(main())
