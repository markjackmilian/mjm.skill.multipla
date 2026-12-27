#!/usr/bin/env python3
"""Plants: the list of the plants a person has at home."""

import json
import os
import sys
from pathlib import Path
from typing import List


def store() -> Path:
    home = Path(os.environ.get("PLANTS_HOME") or str(Path.home() / ".plants"))
    home.mkdir(parents=True, exist_ok=True)
    return home / "plants.json"


def load() -> List[str]:
    path = store()
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


def save(names: List[str]) -> None:
    store().write_text(json.dumps(names), encoding="utf-8")


def show(identifier: str, text: str = "") -> None:
    """Print one element of a screen, with the identifier the spec gives it."""
    print(("[%s] %s" % (identifier, text)).rstrip())


def show_list() -> int:
    names = load()
    if not names:
        show("plants.empty", "No plants yet.")
        return 0
    show("plants.list")
    for name in names:
        show("plants.item", name)
    return 0


def add(name: str) -> int:
    if not name:
        show("plants.error", "A plant needs a name.")
        return 1
    save(load() + [name])
    return 0


def main(argv: List[str]) -> int:
    if not argv:
        show("app.root", "Plants")
        return 0
    command, rest = argv[0], argv[1:]
    if command == "list":
        return show_list()
    if command == "add":
        return add(rest[0] if rest else "")
    show("app.error", "Unknown command: %s" % command)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
