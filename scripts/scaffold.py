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

# The iOS agent uses SwiftData, which needs iOS 17. 21 is the lowest Android version
# Jetpack Compose supports and 36 is the template's target.
MIN_IOS_MAJOR = 17
MIN_ANDROID_SDK = 21
MAX_ANDROID_SDK = 36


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


def check_min_os(value: object) -> None:
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[0-9]+(\.[0-9]+){0,2}", value)
        or int(value.split(".")[0]) < MIN_IOS_MAJOR
    ):
        raise ScaffoldError(
            'platforms.ios.min_os must be a version string such as "18.0", %d or later: %r'
            % (MIN_IOS_MAJOR, value)
        )


def check_min_sdk(value: object) -> None:
    is_integer = isinstance(value, int) and not isinstance(value, bool)
    is_digits = isinstance(value, str) and re.fullmatch(r"[0-9]{2}", value)
    if not (is_integer or is_digits) or not MIN_ANDROID_SDK <= int(value) <= MAX_ANDROID_SDK:
        raise ScaffoldError(
            "platforms.android.min_sdk must be an integer from %d to %d: %r"
            % (MIN_ANDROID_SDK, MAX_ANDROID_SDK, value)
        )


def check_device_name(field: str, value: object) -> None:
    """Device names are written into run-tests.sh, so nothing special to a shell may pass."""
    if (
        not isinstance(value, str)
        or not value.strip()
        or not re.fullmatch(r"[A-Za-z0-9 ()._-]+", value)
    ):
        raise ScaffoldError(
            "%s must be a device name containing only letters, digits, spaces, parentheses,"
            " dots, underscores and hyphens: %r" % (field, value)
        )


def template_language(config: dict) -> str:
    language = config.get("spec_language", "en")
    if not isinstance(language, str) or not re.fullmatch(r"[a-z]{2}", language):
        raise ScaffoldError(
            "spec_language must be a two-letter lowercase code such as 'en': %r" % (language,)
        )
    return language


def placeholders(config: dict) -> Dict[str, str]:
    name = config.get("name")
    if not isinstance(name, str) or not name.strip():
        raise ScaffoldError("name must be a non-empty string")
    name = name.strip()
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
        if key == "ios":
            check_min_os(settings["min_os"])
            check_device_name("platforms.ios.simulator", settings["simulator"])
        elif key == "android":
            check_min_sdk(settings["min_sdk"])
            check_device_name("platforms.android.avd", settings["avd"])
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

    spec_source = templates / "spec" / template_language(config)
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
    except (ScaffoldError, OSError) as error:
        print("scaffold: %s" % error, file=sys.stderr)
        return 2
    print("created: %s" % ", ".join(created))
    return 0


if __name__ == "__main__":
    sys.exit(main())
