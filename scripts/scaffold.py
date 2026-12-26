#!/usr/bin/env python3
"""Create the spec and the native project skeletons of a multinative app repository.

Reads multinative.json in the target repository and copies the plugin
templates into it, replacing the placeholders in file contents and paths.
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

PLATFORM_FIELDS = {
    "ios": {
        "bundle_id": "__BUNDLE_ID__",
        "min_os": "__IOS_MIN_OS__",
        "simulator": "__IOS_SIMULATOR__",
    },
    "android": {
        "application_id": "__APPLICATION_ID__",
        "min_sdk": "__ANDROID_MIN_SDK__",
        "avd": "__ANDROID_AVD__",
    },
}

# The Android application ID becomes the Kotlin package, so none of its segments
# may be a Kotlin hard keyword or a Java keyword or literal.
RESERVED_WORDS = frozenset(
    """
    as break class continue do else false for fun if in interface is null object
    package return super this throw true try typealias typeof val var when while
    abstract assert boolean byte case catch char const default double enum extends
    final finally float goto implements import instanceof int long native new
    private protected public short static strictfp switch synchronized throws
    transient void volatile
    """.split()
)


class ScaffoldError(Exception):
    """The repository cannot be scaffolded as requested."""


def is_safe_in_name(character: str) -> bool:
    """Letters and their marks in any script, digits and a little punctuation."""
    category = unicodedata.category(character)
    return category[0] in "LM" or category == "Nd" or character in " -_.'"


def check_application_id(value: str) -> None:
    segments = value.split(".")
    if len(segments) < 2 or not all(
        re.fullmatch(r"[A-Za-z][A-Za-z0-9_]*", segment) for segment in segments
    ):
        raise ScaffoldError(
            "platforms.android.application_id must have at least two dot-separated segments,"
            " each starting with a letter and containing only letters, digits and"
            " underscores: %s" % value
        )
    for segment in segments:
        if segment in RESERVED_WORDS:
            raise ScaffoldError(
                "platforms.android.application_id contains the reserved word '%s': %s"
                % (segment, value)
            )


def check_bundle_id(value: str) -> None:
    segments = value.split(".")
    if len(segments) < 2 or not all(
        re.fullmatch(r"[A-Za-z0-9-]+", segment) for segment in segments
    ):
        raise ScaffoldError(
            "platforms.ios.bundle_id must have at least two dot-separated segments"
            " containing only letters, digits and hyphens: %s" % value
        )


def placeholders(config: dict) -> Dict[str, str]:
    name = str(config.get("name", "")).strip()
    if not all(is_safe_in_name(character) for character in name):
        raise ScaffoldError(
            "name may contain only letters, digits, spaces, hyphens, underscores, dots"
            " and apostrophes: %s" % name
        )
    target = re.sub(r"[^A-Za-z0-9]", "", unicodedata.normalize("NFKD", name))
    if not target or target[0].isdigit():
        raise ScaffoldError("name must contain letters and must not start with a digit")
    values = {"__APP_NAME__": name, "__APP_TARGET__": target}
    for key, settings in config.get("platforms", {}).items():
        if not isinstance(settings, dict):
            raise ScaffoldError("platforms.%s in multinative.json must be a JSON object" % key)
        for field, placeholder in PLATFORM_FIELDS.get(key, {}).items():
            if field not in settings:
                raise ScaffoldError("platforms.%s.%s is missing in multinative.json" % (key, field))
            values[placeholder] = str(settings[field])
    if "__BUNDLE_ID__" in values:
        check_bundle_id(values["__BUNDLE_ID__"])
    if "__APPLICATION_ID__" in values:
        check_application_id(values["__APPLICATION_ID__"])
        values["__PACKAGE_PATH__"] = values["__APPLICATION_ID__"].replace(".", "/")
    return values


def substitute(text: str, values: Dict[str, str]) -> str:
    for placeholder, value in values.items():
        text = text.replace(placeholder, value)
    return text


def render_tree(source: Path, destination: Path, values: Dict[str, str]) -> None:
    for path in sorted(source.rglob("*")):
        if path.is_dir():
            continue
        relative = substitute(path.relative_to(source).as_posix(), values)
        target = destination / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        try:
            text = path.read_bytes().decode("utf-8")
        except UnicodeDecodeError:
            shutil.copy2(str(path), str(target))
            continue
        target.write_bytes(substitute(text, values).encode("utf-8"))
        shutil.copymode(str(path), str(target))


def scaffold(repo: Path, templates: Path = TEMPLATES) -> List[str]:
    config_path = repo / "multinative.json"
    if not config_path.is_file():
        raise ScaffoldError("multinative.json not found in %s" % repo)
    try:
        config = json.loads(config_path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise ScaffoldError("multinative.json is not valid JSON: %s" % error)
    if not isinstance(config, dict):
        raise ScaffoldError("multinative.json does not contain a JSON object")
    if not isinstance(config.get("platforms", {}), dict):
        raise ScaffoldError("platforms in multinative.json must be a JSON object")
    platforms = list(config.get("platforms", {}))
    if not platforms:
        raise ScaffoldError("multinative.json lists no platforms")
    unknown = [key for key in platforms if key not in PLATFORM_FIELDS]
    if unknown:
        raise ScaffoldError("unknown platform in multinative.json: %s" % ", ".join(unknown))

    spec_source = templates / "spec" / str(config.get("spec_language", "en"))
    if not spec_source.is_dir():
        spec_source = templates / "spec" / "en"
    plan: List[Tuple[str, Path]] = [("spec", spec_source)]
    plan += [(key, templates / key) for key in platforms]

    for name, source in plan:
        if not source.is_dir():
            raise ScaffoldError("no template for '%s' in %s" % (name, templates))
        if (repo / name).exists():
            raise ScaffoldError("%s/ already exists; refusing to overwrite it" % name)

    values = placeholders(config)
    for name, source in plan:
        render_tree(source, repo / name, values)
    return [name for name, _ in plan]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold a multinative app repository from multinative.json."
    )
    parser.add_argument("repo", help="target repository containing multinative.json")
    parser.add_argument(
        "--templates", default=str(TEMPLATES), help="templates folder (default: the plugin's)"
    )
    args = parser.parse_args(argv)
    try:
        created = scaffold(Path(args.repo).resolve(), Path(args.templates).resolve())
    except ScaffoldError as error:
        print("scaffold: %s" % error, file=sys.stderr)
        return 2
    print("created: %s" % ", ".join(created))
    return 0


if __name__ == "__main__":
    sys.exit(main())
