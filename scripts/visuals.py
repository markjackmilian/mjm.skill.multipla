#!/usr/bin/env python3
"""The look of the screens: visual references, captures and approvals.

A reference is a picture of how a screen must look, in spec/ui. A capture is what a
platform showed in its last test run. This script pairs them, says which pairs the
user has not approved yet, and records an approval. It never judges a capture against
a picture of another app: a reviewer lists the differences and the user decides.

    visuals.py [repo]                                  the state of every reference
    visuals.py [repo] --note <platform> <ref> <text>   a difference, for the review page
    visuals.py [repo] --approve <platform> <ref>...    the user approved these captures
    visuals.py [repo] --supersede <ref>...             the look of these is about to change

It exits with 0 when every reference is approved on every platform it applies to, or
when there is none, 1 when one is not, 2 when the references cannot be read, a picture
contradicts the source of its reference, a name does not exist or there is no capture to
note. With --note alone it exits with 0 once the notes are recorded. The list of the pairs
to review gives a short digest of each capture, which tells one capture from the next.
"""
from __future__ import annotations

import argparse
import hashlib
import html
import json
import re
import shutil
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple
from urllib.parse import quote

import pictures
import platforms as catalog
import traceability as trace
from platforms import Platform

APPROVED = "approved"
TO_REVIEW = "to_review"
CHANGED = "changed"
MISSING = "missing"
NOT_APPLICABLE = "n/a"

CAPTURED = "captured"
RECONSTRUCTED = "reconstructed"
SUPERSEDED = "superseded"
SOURCES = (CAPTURED, RECONSTRUCTED, SUPERSEDED)

UI = "spec/ui"
TOKENS = "spec/brand/tokens.json"
TRACE = "trace/ui"
RECORDS = TRACE + "/approved.json"
NOTES = TRACE + "/notes.json"
PAGE = TRACE + "/review.html"

NAME = re.compile(r"([a-z][a-z0-9-]*)\.([a-z][a-z0-9-]*)\.(light|dark)")
# A row of the table of references: the only rows whose first cell is in backticks.
ROW = re.compile(r"^\s*\|\s*`([^`]*)`\s*\|([^|]*)\|([^|]*)\|([^|]*)\|\s*$")
REFERENCE_LINE = re.compile(r"^\s*-\s*(?:Riferimento|Reference)\s*:\s*(.+?)\s*$", re.IGNORECASE)

VisualError = catalog.RepositoryError


@dataclass
class Reference:
    name: str
    screen: str
    # The path of its picture without what comes after the mode: spec/ui/cart/full.light
    stem: Path
    page: Path
    layout: str
    source: str
    platforms: Optional[Set[str]] = None
    device: str = ""

    def applies(self, key: str) -> bool:
        return self.platforms is None or key in self.platforms

    def own_picture(self, key: str) -> Path:
        return self.stem.with_name("%s.%s.png" % (self.stem.name, key))

    @property
    def shared_picture(self) -> Path:
        return self.stem.with_name(self.stem.name + ".png")

    @property
    def set_aside(self) -> Path:
        """The shared picture after --supersede: kept for the record, followed by nobody."""
        return self.stem.with_name("%s.%s.png" % (self.stem.name, SUPERSEDED))

    def picture(self, key: str) -> Optional[Path]:
        """What this reference looks like on a platform, or None when only words say it."""
        if self.own_picture(key).is_file():
            return self.own_picture(key)
        return self.shared_picture if self.source == CAPTURED else None


@dataclass
class Cell:
    status: str
    reason: str = ""


@dataclass
class State:
    platforms: List[Platform]
    references: List[Reference]
    cells: Dict[Tuple[str, str], Cell] = field(default_factory=dict)
    # What --approve asked for and could not be recorded.
    refused: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return all(cell.status in (APPROVED, NOT_APPLICABLE) for cell in self.cells.values())


def tables_of(lines: List[str]) -> List[List[Tuple[int, str]]]:
    """The runs of lines that start with a pipe, each line with its number."""
    tables: List[List[Tuple[int, str]]] = []
    current: List[Tuple[int, str]] = []
    for number, line in enumerate(lines, 1):
        if line.lstrip().startswith("|"):
            current.append((number, line))
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return tables


def cells_of(line: str) -> List[str]:
    return [cell.strip() for cell in line.strip().strip("|").split("|")]


def is_separator(line: str) -> bool:
    return all(re.fullmatch(r":?-+:?", cell) for cell in cells_of(line))


def is_references_table(table: List[Tuple[int, str]]) -> bool:
    """A table is the table of references when a row of three cells or more starts with a
    reference name or ends with a source."""
    for _, line in table:
        cells = cells_of(line)
        if len(cells) < 3:
            continue
        if NAME.fullmatch(cells[0].strip("`")) or cells[-1] in SOURCES:
            return True
    return False


def rows_of(table: List[Tuple[int, str]]) -> List[Tuple[int, str]]:
    """The rows of a table of references, without its header and its separator."""
    if len(table) > 1 and is_separator(table[1][1]):
        table = table[1:]
    return [(number, line) for number, line in table if not is_separator(line)]


def parse_row(
    where: str, number: int, line: str, page: Path, layout: str, known: Set[str], active: Set[str]
) -> Reference:
    row = ROW.match(line)
    if not row:
        raise VisualError(
            "%s line %d: a row of the table of references has four cells and its name in backticks"
            % (where, number)
        )
    name, restriction_cell, device, source = (cell.strip() for cell in row.groups())
    parts = NAME.fullmatch(name)
    if not parts:
        raise VisualError(
            "%s line %d: a reference is named <screen>.<state>.<light or dark>: %r"
            % (where, number, name)
        )
    if parts.group(1) != page.stem:
        raise VisualError("%s line %d: %s belongs in %s.md" % (where, number, name, parts.group(1)))
    if source not in SOURCES:
        raise VisualError(
            "%s line %d: the source of %s must be one of %s: %r"
            % (where, number, name, ", ".join(SOURCES), source)
        )
    restriction = None
    if restriction_cell != "all":
        restriction = {part.strip() for part in restriction_cell.split(",") if part.strip()}
        unknown = sorted(restriction - known)
        if unknown or not restriction & active:
            raise VisualError(
                "%s line %d: %s must apply to 'all' or to platforms of this app: %r"
                % (where, number, name, restriction_cell)
            )
    return Reference(
        name=name,
        screen=page.stem,
        stem=page.parent / page.stem / ("%s.%s" % parts.group(2, 3)),
        page=page,
        layout=layout,
        source=source,
        platforms=restriction,
        device=device,
    )


def read_page(
    repo: Path, page: Path, known: Set[str], active: Set[str], references: Dict[str, Reference]
) -> None:
    """Adds the references of one layout file. Its other tables stay in its layout."""
    where = page.relative_to(repo).as_posix()
    lines = trace.read_source(page).splitlines()
    tables = [table for table in tables_of(lines) if is_references_table(table)]
    skipped = {number for table in tables for number, _ in table}
    layout = "\n".join(line for number, line in enumerate(lines, 1) if number not in skipped)
    rows = [row for table in tables for row in rows_of(table)]
    for number, line in rows:
        reference = parse_row(where, number, line, page, layout, known, active)
        if reference.name in references:
            raise VisualError("%s line %d: %s is there twice" % (where, number, reference.name))
        references[reference.name] = reference


def read_references(repo: Path, platforms: List[Platform]) -> List[Reference]:
    """Every row of the tables of references, in the order of the files."""
    known = set(catalog.BY_KEY) | {platform.key for platform in platforms}
    active = {platform.key for platform in platforms}
    references: Dict[str, Reference] = {}
    for page in sorted((repo / UI).glob("*.md")):
        read_page(repo, page, known, active, references)
    check_pictures(repo, references.values(), platforms)
    return list(references.values())


def check_pictures(
    repo: Path, references: Iterable[Reference], platforms: List[Platform]
) -> None:
    """Every reference has the pictures its source promises, and every picture its reference."""
    references = list(references)
    if not references:
        return  # Whatever pictures spec/ui holds, they are not references.
    expected = set()
    for reference in references:
        own = [reference.own_picture(platform.key) for platform in platforms]
        expected.update(own + [reference.shared_picture, reference.set_aside])
        check_source(repo, reference, own)
        for platform in platforms:
            if not reference.applies(platform.key):
                continue
            picture = reference.picture(platform.key)
            if picture is not None and not picture.is_file():
                raise VisualError(
                    "%s has no picture: %s" % (reference.name, picture.relative_to(repo).as_posix())
                )
    for picture in sorted((repo / UI).glob("*/*")):
        if picture.is_file() and not picture.name.startswith(".") and picture not in expected:
            raise VisualError(
                "%s belongs to no reference" % picture.relative_to(repo).as_posix()
            )


def check_source(repo: Path, reference: Reference, own: List[Path]) -> None:
    """No picture is there that the source of its reference says nobody follows."""
    shared = reference.shared_picture
    kept = [path.relative_to(repo).as_posix() for path in own if path.is_file()]
    if reference.source == RECONSTRUCTED and (shared.is_file() or kept):
        if shared.is_file():
            kept.insert(0, shared.relative_to(repo).as_posix())
        advice = "the source should be `captured`"
        if not shared.is_file():
            advice += ", or `superseded` when another platform has no picture"
        raise VisualError(
            "%s has a picture, %s, but its source is reconstructed: %s"
            % (reference.name, ", ".join(kept), advice)
        )
    if reference.source == SUPERSEDED and shared.is_file():
        # --supersede moves the old picture away, so this one came later.
        remove = "delete %s and " % ", ".join(kept) if kept else ""
        raise VisualError(
            "%s is superseded, so nobody follows its picture %s: if it is a new picture, "
            "%sset the source to `captured`; if it is the old one, rename it to %s"
            % (reference.name, shared.relative_to(repo).as_posix(), remove, reference.set_aside.name)
        )


def scenarios_by_reference(
    repo: Path, references: List[Reference]
) -> Dict[str, List[trace.Scenario]]:
    known: Dict[str, List[trace.Scenario]] = {reference.name: [] for reference in references}
    for scenario in trace.parse_scenarios(repo):
        for line in scenario.text:
            match = REFERENCE_LINE.match(line)
            if not match:
                continue
            for name in (part.strip().strip("`") for part in match.group(1).split(",")):
                if name in known:
                    known[name].append(scenario)
                elif references or NAME.fullmatch(name):
                    raise VisualError("%s names an unknown reference: %s" % (scenario.id, name))
    return known


def basis(repo: Path, reference: Reference, key: str) -> str:
    """Identifies what a capture was approved against: picture, layout and tokens."""
    digest = hashlib.sha256()
    picture = reference.picture(key)
    tokens = repo / TOKENS
    words = "\n".join(
        " ".join(line.split()) for line in reference.layout.splitlines() if line.strip()
    )
    for part in (
        picture.read_bytes() if picture else b"",
        words.encode("utf-8"),
        tokens.read_bytes() if tokens.is_file() else b"",
        reference.source.encode("utf-8"),
        reference.device.encode("utf-8"),
    ):
        digest.update(hashlib.sha256(part).digest())
    return digest.hexdigest()[:16]


def read_json(repo: Path, name: str) -> dict:
    path = repo / name
    if not path.is_file():
        return {}
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise VisualError("%s is not valid JSON: %s" % (name, error))
    if not isinstance(content, dict) or not all(isinstance(v, dict) for v in content.values()):
        raise VisualError("%s must map each reference to its platforms" % name)
    return content


def read_notes(repo: Path) -> dict:
    """The notes kept for the review page: per reference and platform, a capture and its texts."""
    notes = read_json(repo, NOTES)
    for name, by_platform in notes.items():
        for key, kept in by_platform.items():
            if not isinstance(kept, dict):
                raise VisualError("%s: the notes of %s on %s are malformed" % (NOTES, name, key))
            texts = kept.get("notes")
            if not (
                isinstance(kept.get("capture"), str)
                and isinstance(texts, list)
                and all(isinstance(text, str) for text in texts)
            ):
                raise VisualError("%s: the notes of %s on %s are malformed" % (NOTES, name, key))
    return notes


def write_json(repo: Path, name: str, content: dict) -> None:
    path = repo / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(content, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def capture_of(repo: Path, platform: Platform, name: str) -> Path:
    return repo / platform.captures / (name + ".png")


def digest_of(capture: Path) -> str:
    return hashlib.sha256(capture.read_bytes()).hexdigest()


def approved_picture(repo: Path, key: str, name: str) -> Path:
    return repo / TRACE / key / (name + ".png")


def look(
    repo: Path,
    reference: Reference,
    platform: Platform,
    shown: bool,
    old_run: Optional[str],
    record: Optional[str],
) -> Cell:
    """The state of one reference on one platform it applies to."""
    if not shown:
        return Cell(MISSING, "no scenario of this platform names it")
    if not platform.captures:
        return Cell(MISSING, "the contract of this platform names no captures folder")
    capture = capture_of(repo, platform, reference.name)
    if not capture.is_file():
        return Cell(MISSING, "the last test run left no capture")
    if old_run:
        return Cell(MISSING, "the last test run is older than %s" % old_run)
    approved = approved_picture(repo, platform.key, reference.name)
    if record is None or not approved.is_file():
        return Cell(TO_REVIEW)
    if record != basis(repo, reference, platform.key):
        return Cell(CHANGED, "the picture, the layout or the tokens changed after the approval")
    if not pictures.same(approved, capture):
        return Cell(CHANGED, "the screen looks different from the approved one")
    return Cell(APPROVED)


def build_state(repo: Path) -> State:
    platforms = catalog.active_platforms(catalog.load_config(repo))
    state = State(platforms, read_references(repo, platforms))
    scenarios = scenarios_by_reference(repo, state.references)
    if not state.references:
        return state
    records = read_json(repo, RECORDS)
    for platform in platforms:
        old_run = trace.changed_since_the_run(repo, platform)
        for reference in state.references:
            cell = Cell(NOT_APPLICABLE)
            if reference.applies(platform.key):
                shown = any(trace.applies(s, platform.key) for s in scenarios[reference.name])
                record = records.get(reference.name, {}).get(platform.key)
                cell = look(repo, reference, platform, shown, old_run, record)
            state.cells[reference.name, platform.key] = cell
    return state


def find(state: State, key: str, name: str, option: str) -> Tuple[Platform, Reference]:
    platform = next((p for p in state.platforms if p.key == key), None)
    if platform is None:
        raise VisualError("%s: %s is not a platform of this app" % (option, key))
    reference = next((r for r in state.references if r.name == name), None)
    if reference is None or not reference.applies(key):
        raise VisualError("%s: %s is not a reference of %s" % (option, name, key))
    return platform, reference


def approve(repo: Path, state: State, pairs: Iterable[Tuple[str, str]]) -> List[str]:
    """Record the captures the user approved. Returns what could not be recorded."""
    refused = []
    found = [find(state, key, name, "--approve") for key, name in pairs]
    records = read_json(repo, RECORDS)
    for platform, reference in found:
        key, name = platform.key, reference.name
        cell = state.cells[name, key]
        if cell.status == MISSING:
            refused.append("%s on %s was not approved: %s" % (name, key, cell.reason))
            continue
        capture = capture_of(repo, platform, name)
        approved = approved_picture(repo, key, name)
        approved.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(str(capture), str(approved))
        if reference.source == SUPERSEDED:
            # The old app no longer says how this screen looks: from now on the app does.
            reference.stem.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(str(capture), str(reference.own_picture(key)))
        records.setdefault(name, {})[key] = basis(repo, reference, key)
    write_json(repo, RECORDS, records)
    return refused


def note(repo: Path, state: State, differences: Iterable[Iterable[str]]) -> None:
    """Keep differences for the review page, each for as long as its capture stays the same.

    Nothing is written when one of them cannot be recorded.
    """
    notes = read_notes(repo)
    for key, name, text in differences:
        platform, _ = find(state, key, name, "--note")
        capture = capture_of(repo, platform, name)
        if not platform.captures or not capture.is_file():
            raise VisualError("--note: there is no capture of %s on %s" % (name, key))
        digest = digest_of(capture)[:16]
        kept = notes.setdefault(name, {}).get(key, {})
        if kept.get("capture") != digest:
            kept = {"capture": digest, "notes": []}
        if text not in kept["notes"]:
            kept["notes"].append(text)
        notes[name][key] = kept
    write_json(repo, NOTES, notes)
    keep_out_of_git(repo)


def keep_out_of_git(repo: Path) -> None:
    """The review page and the notes are not committed: the folder says so."""
    ignored = repo / TRACE / ".gitignore"
    if not ignored.exists():
        ignored.parent.mkdir(parents=True, exist_ok=True)
        ignored.write_text("review.html\nnotes.json\n", encoding="utf-8")


def supersede(repo: Path, state: State, names: Iterable[str]) -> None:
    """The look of these references is about to change: their pictures no longer hold."""
    targets = []
    for name in names:
        reference = next((r for r in state.references if r.name == name), None)
        if reference is None:
            raise VisualError("--supersede: %s is not a reference" % name)
        targets.append(reference)
    for reference in targets:
        name = reference.name
        lines = reference.page.read_text(encoding="utf-8").splitlines(keepends=True)
        for index, line in enumerate(lines):
            row = ROW.match(line)
            if row and row.group(1).strip() == name:
                start, end = row.span(4)
                lines[index] = "%s %s %s" % (line[:start], SUPERSEDED, line[end:])
        reference.page.write_text("".join(lines), encoding="utf-8")
        for platform in state.platforms:
            own = reference.own_picture(platform.key)
            if own.is_file():
                own.unlink()
        if reference.shared_picture.is_file():
            # Out of the way, so that a picture found there later can only be a new one.
            reference.shared_picture.replace(reference.set_aside)


LABELS = {
    "en": {
        "title": "Look of the screens",
        "reference": "Reference",
        APPROVED: "approved",
        TO_REVIEW: "to review",
        CHANGED: "changed",
        MISSING: "missing",
        NOT_APPLICABLE: "not applicable",
        "reasons": "Why",
        "pairs": "To review",
        "none": "This app has no visual references.",
        "aligned": "Result: every look is approved",
        "misaligned": "Result: not every look is approved",
        "wanted": "Reference",
        "shown": "This platform",
        "words": "There is no picture of this one: the layout below says how it must look.",
    },
    "it": {
        "title": "Aspetto delle schermate",
        "reference": "Riferimento",
        APPROVED: "approvato",
        TO_REVIEW: "da rivedere",
        CHANGED: "cambiato",
        MISSING: "manca",
        NOT_APPLICABLE: "non applicabile",
        "reasons": "Perché",
        "pairs": "Da rivedere",
        "none": "Questa app non ha riferimenti visivi.",
        "aligned": "Risultato: ogni aspetto è approvato",
        "misaligned": "Risultato: non ogni aspetto è approvato",
        "wanted": "Riferimento",
        "shown": "Questa piattaforma",
        "words": "Di questo non c'è un'immagine: la disposizione qui sotto dice come deve apparire.",
    },
}


def pairs_to_review(state: State) -> List[Tuple[Platform, Reference]]:
    return [
        (platform, reference)
        for platform in state.platforms
        for reference in state.references
        if state.cells[reference.name, platform.key].status in (TO_REVIEW, CHANGED)
    ]


def render(repo: Path, state: State, language: str) -> str:
    labels = LABELS.get(language, LABELS["en"])
    if not state.references:
        return labels["none"] + "\n"
    lines = ["# " + labels["title"], ""]
    lines.append(
        "| " + " | ".join([labels["reference"]] + [p.label for p in state.platforms]) + " |"
    )
    lines.append("|" + "---|" * (len(state.platforms) + 1))
    reasons = []
    for reference in state.references:
        cells = [state.cells[reference.name, p.key] for p in state.platforms]
        lines.append(
            "| " + " | ".join(["`%s`" % reference.name] + [labels[c.status] for c in cells]) + " |"
        )
        for platform, cell in zip(state.platforms, cells):
            if cell.reason:
                reasons.append("- %s, `%s`: %s" % (platform.label, reference.name, cell.reason))
    if reasons:
        lines += ["", "## " + labels["reasons"]] + reasons
    pairs = pairs_to_review(state)
    if pairs:
        lines += ["", "## " + labels["pairs"]]
        for platform, reference in pairs:
            picture = reference.picture(platform.key)
            capture = capture_of(repo, platform, reference.name)
            lines.append(
                "- `%s` `%s`: reference %s, capture `%s`, layout `%s`, digest `%s`"
                % (
                    platform.key,
                    reference.name,
                    "`%s`" % picture.relative_to(repo).as_posix() if picture else "none",
                    capture.relative_to(repo).as_posix(),
                    reference.page.relative_to(repo).as_posix(),
                    digest_of(capture)[:8],
                )
            )
        lines += ["", "Page: `%s`" % PAGE]
    lines += ["", "**%s**" % labels["aligned" if state.ok else "misaligned"], ""]
    return "\n".join(lines)


STYLE = """
body { font: 16px system-ui, sans-serif; margin: 2rem; color-scheme: light dark; }
section { margin-bottom: 3rem; }
.pair { display: flex; gap: 2rem; flex-wrap: wrap; align-items: flex-start; }
figure { margin: 0; }
img { width: 320px; max-width: 100%; border: 1px solid #8888; }
figcaption { margin-bottom: .5rem; font-weight: 600; }
pre { white-space: pre-wrap; max-width: 60rem; }
"""


def render_page(repo: Path, state: State, language: str) -> str:
    """The pairs to review, side by side. Paths are relative to the page."""
    labels = LABELS.get(language, LABELS["en"])
    notes = read_notes(repo)

    def figure(title: str, path: Path) -> str:
        source = "../../" + quote(path.relative_to(repo).as_posix())
        return '<figure><figcaption>%s</figcaption><img src="%s" alt=""></figure>' % (
            html.escape(title), source,
        )

    parts = [
        "<!DOCTYPE html>",
        '<html lang="%s"><head><meta charset="utf-8">' % html.escape(language),
        "<title>%s</title><style>%s</style></head><body>" % (html.escape(labels["title"]), STYLE),
        "<h1>%s</h1>" % html.escape(labels["title"]),
    ]
    for platform, reference in pairs_to_review(state):
        capture = capture_of(repo, platform, reference.name)
        picture = reference.picture(platform.key)
        parts.append(
            "<section><h2>%s · %s</h2>" % (html.escape(reference.name), html.escape(platform.label))
        )
        if picture is None:
            parts.append("<p>%s</p>" % html.escape(labels["words"]))
        kept = notes.get(reference.name, {}).get(platform.key, {})
        if kept.get("capture") == digest_of(capture)[:16]:
            items = "".join("<li>%s</li>" % html.escape(text) for text in kept["notes"])
            parts.append("<ul>%s</ul>" % items)
        parts.append('<div class="pair">')
        if picture is not None:
            parts.append(figure(labels["wanted"], picture))
        parts.append(figure(labels["shown"], capture))
        parts.append("</div>")
        if picture is None:
            parts.append("<pre>%s</pre>" % html.escape(reference.layout.strip()))
        parts.append("</section>")
    parts.append("</body></html>\n")
    return "\n".join(parts)


def write_page(repo: Path, state: State, language: str) -> None:
    page = repo / PAGE
    if pairs_to_review(state):
        page.parent.mkdir(parents=True, exist_ok=True)
        keep_out_of_git(repo)
        page.write_text(render_page(repo, state, language), encoding="utf-8")
    elif page.exists():
        page.unlink()


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="The look of the screens of a multipla app.")
    parser.add_argument(
        "repo", nargs="?", default=".", help="app repository (default: current directory)"
    )
    parser.add_argument(
        "--approve", nargs="+", action="append", default=[], metavar=("PLATFORM", "REFERENCE"),
        help="record the captures the user approved on a platform",
    )
    parser.add_argument(
        "--note", nargs=3, action="append", default=[], metavar=("PLATFORM", "REFERENCE", "TEXT"),
        help="keep a difference for the review page",
    )
    parser.add_argument(
        "--supersede", nargs="+", default=[], metavar="REFERENCE",
        help="the look of these references is about to change: their pictures no longer hold",
    )
    args = parser.parse_args(argv)
    repo = Path(args.repo).resolve()
    refused: List[str] = []
    try:
        language = str(catalog.load_config(repo).get("spec_language", "en"))
        read_notes(repo)
        if any(len(names) < 2 for names in args.approve):
            raise VisualError("--approve needs a platform and at least one reference")
        state = build_state(repo)
        if args.supersede:
            supersede(repo, state, args.supersede)
        if args.note:
            note(repo, state, args.note)
        if args.approve:
            pairs = [(names[0], name) for names in args.approve for name in names[1:]]
            refused = approve(repo, state, pairs)
        if args.supersede or args.approve:
            state = build_state(repo)
        write_page(repo, state, language)
        print(render(repo, state, language))
    except (VisualError, OSError) as error:
        print("visuals: %s" % error, file=sys.stderr)
        return 2
    for problem in refused:
        print("visuals: %s" % problem, file=sys.stderr)
    if args.note and not (args.approve or args.supersede):
        return 0  # A note is written while a look waits for the user: that is no failure.
    return 0 if state.ok else 1


if __name__ == "__main__":
    sys.exit(main())
