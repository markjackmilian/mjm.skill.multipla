#!/usr/bin/env python3
"""Create the spec and the native project skeletons of a multipla app repository.

Reads multipla.json in the target repository and copies the plugin
templates into it, replacing the placeholders in file contents and paths.
It creates the folder of every platform that has a pack. A platform without a
pack has no template: its folder is built by the general agent, to the contract
the platform writes in multipla.json. platforms.py knows the packs; this file
knows which values each of them accepts.
"""
from __future__ import annotations

import argparse
import re
import shutil
import sys
import unicodedata
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import platforms as catalog

TEMPLATES = Path(__file__).resolve().parent.parent / "templates"

PLATFORM_FIELDS = {platform.key: platform.fields for platform in catalog.CATALOG}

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


# One kind of error for everything that is wrong with the app repository.
ScaffoldError = catalog.RepositoryError


def is_safe_in_name(character: str) -> bool:
    """Letters and their marks in any script, digits and a little punctuation."""
    category = unicodedata.category(character)
    return category[0] in "LM" or category == "Nd" or character in " -_.'"


def check_application_id(value: object) -> None:
    value = str(value)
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


def check_bundle_id(value: object) -> None:
    value = str(value)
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


def check_simulator(value: object) -> None:
    check_device_name("platforms.ios.simulator", value)


def check_avd(value: object) -> None:
    check_device_name("platforms.android.avd", value)


# What each platform accepts in each of its fields. A field the catalog lists must have a check.
FIELD_CHECKS = {
    "ios": {"bundle_id": check_bundle_id, "min_os": check_min_os, "simulator": check_simulator},
    "android": {"application_id": check_application_id, "min_sdk": check_min_sdk, "avd": check_avd},
}


def spec_template(config: dict, templates: Path) -> Path:
    """The spec template of the spec language, or the English one when it has none."""
    catalog.language(config, "conversation_language")
    source = templates / "spec" / str(catalog.language(config, "spec_language", "en"))
    return source if source.is_dir() else templates / "spec" / "en"


def placeholders(config: dict, packs: List[str]) -> Dict[str, str]:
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
    for key in packs:
        settings = config["platforms"][key]
        fields = PLATFORM_FIELDS[key]
        for field in fields:
            if field not in settings:
                raise ScaffoldError("platforms.%s.%s is missing in multipla.json" % (key, field))
        for field, placeholder in fields.items():
            FIELD_CHECKS[key][field](settings[field])
            values[placeholder] = str(settings[field])
    if "__APPLICATION_ID__" in values:
        # The Android application ID is also the Kotlin package, so it becomes folders.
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


def without_a_pack(config: dict) -> List[str]:
    """The platforms scaffold.py creates nothing for: the general agent builds them."""
    return [platform.key for platform in catalog.active_platforms(config) if not platform.pack]


GUIDE = "CLAUDE.md"
ENTRY_SKILL = "multipla:go"


def read_guide(repo: Path) -> Optional[str]:
    """The CLAUDE.md the repository already has, if any."""
    target = repo / GUIDE
    if not target.exists():
        return None
    try:
        return target.read_text(encoding="utf-8")
    except UnicodeDecodeError as error:
        raise ScaffoldError("%s is not valid UTF-8: %s" % (GUIDE, error))


def write_guide(repo: Path, templates: Path) -> None:
    """Give the repository the CLAUDE.md that sends every request to the entry skill.

    One that is already there is kept, and gets the section only if it lacks it.
    """
    source = templates / "repo" / GUIDE
    if not source.is_file():
        return
    section = source.read_text(encoding="utf-8")
    target = repo / GUIDE
    current = read_guide(repo)
    if current is None:
        target.write_text(section, encoding="utf-8")
    elif ENTRY_SKILL not in current:
        target.write_text(current.rstrip("\n") + "\n\n" + section, encoding="utf-8")


def scaffold(repo: Path, templates: Path = TEMPLATES) -> List[str]:
    config = catalog.load_config(repo)
    packs = [platform.key for platform in catalog.active_platforms(config) if platform.pack]
    catalog.agent_skills(config)

    plan: List[Tuple[str, Path]] = [("spec", spec_template(config, templates))]
    plan += [(key, templates / key) for key in packs]

    for name, source in plan:
        if not source.is_dir():
            raise ScaffoldError("no template for '%s' in %s" % (name, templates))
        if (repo / name).exists():
            raise ScaffoldError("%s/ already exists; refusing to overwrite it" % name)

    values = placeholders(config, packs)
    read_guide(repo)  # One that cannot be completed stops here, before anything is written.
    for name, source in plan:
        render_tree(source, repo / name, values)
    write_guide(repo, templates)
    return [name for name, _ in plan]


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold a multipla app repository from multipla.json."
    )
    parser.add_argument("repo", help="target repository containing multipla.json")
    parser.add_argument(
        "--templates", default=str(TEMPLATES), help="templates folder (default: the plugin's)"
    )
    args = parser.parse_args(argv)
    repo, templates = Path(args.repo).resolve(), Path(args.templates).resolve()
    try:
        created = scaffold(repo, templates)
        config = catalog.load_config(repo)
    except (ScaffoldError, OSError) as error:
        print("scaffold: %s" % error, file=sys.stderr)
        return 2
    print("created: %s" % ", ".join(created))
    to_bootstrap = without_a_pack(config)
    if to_bootstrap:
        print("to bootstrap: %s" % ", ".join(to_bootstrap))
    language = config.get("spec_language", "en")
    used = spec_template(config, templates).name
    if used != language:
        print("spec template: %s, because there is none for '%s'" % (used, language))
    return 0


if __name__ == "__main__":
    sys.exit(main())
