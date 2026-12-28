#!/usr/bin/env python3
"""The platforms of a multipla app, and the contract every one of them keeps.

Any platform can be part of an app: what the plugin requires is the contract, not
a name from a list. The contract says where a platform's tests are, how a test is
recognised, and where run-tests.sh leaves the outcomes and the logs.

A platform reaches the contract in one of two ways:

- a pack: the plugin ships its template, its setup guide and its agent, and the
  catalog below holds its contract. Packs are added over time;
- on its own: the platform writes its contract in multipla.json, and the general
  agent builds the project to keep it.

scaffold.py and traceability.py read the platforms from here, and the skills ask
instead of naming a platform:

    platforms.py catalog          the packs, for the init wizard
    platforms.py active [repo]    the platforms and the languages of an app repository
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional, Tuple

ROOT = Path(__file__).resolve().parent.parent
PLUGIN = "multipla"

# Families in the order the wizard shows them.
FAMILIES = {"mobile": "Mobile", "desktop": "Desktop", "web": "Web"}

# The agent of every platform that has no pack.
GENERIC_AGENT = "platform"
# Compares a capture with its visual reference. It belongs to no platform.
REVIEWER_AGENT = "ui-reviewer"
# Reads the old app of a port. It belongs to no platform, and no other agent sees that app.
READER_AGENT = "reader"

# What init reads for a platform that has no pack.
CONTRACT_GUIDE = ROOT / "skills" / "init" / "without-a-pack.md"

# The formats traceability.py can read the outcomes of a test run from.
RESULT_FORMATS = ("junit", "xcresult")

# What a platform without a pack writes under "contract" in multipla.json.
CONTRACT_FIELDS = ("tests", "test_name", "results", "results_format", "logs")

# Folders of an app repository that no platform may take.
RESERVED_KEYS = frozenset({"spec", "trace", "port"})


class RepositoryError(Exception):
    """The app repository cannot be used as it is."""


@dataclass(frozen=True)
class Platform:
    """One platform and its contract.

    The key is the name of the platform's folder in an app repository and, for a
    pack, of its template folder and of its setup guide.
    """

    key: str
    label: str
    family: str = ""
    built_with: str = ""
    # The kind of machine its toolchain runs on, and so where it can be built and tested.
    host: str = ""
    agent: str = GENERIC_AGENT
    # True when the plugin ships this platform: template, setup guide and agent.
    pack: bool = False
    # multipla.json field -> placeholder in the templates
    fields: Dict[str, str] = field(default_factory=dict)
    # Where the tests are, how a test function looks, and where run-tests.sh leaves
    # the outcomes. All paths are relative to the app repository.
    test_glob: str = ""
    test_func: Optional["re.Pattern[str]"] = None
    results: str = ""
    results_format: str = ""
    logs: Tuple[str, ...] = ()
    # Where run-tests.sh leaves one PNG per visual reference; "" when it leaves none.
    captures: str = ""
    # Test sources use // and /* */ comments, which must not be read as tests.
    c_comments: bool = False

    @property
    def tests(self) -> str:
        return "%s/run-tests.sh" % self.key


CATALOG: Tuple[Platform, ...] = (
    Platform(
        key="ios",
        label="iOS",
        family="mobile",
        built_with="Swift, SwiftUI",
        host="macOS",
        agent="ios-swift",
        pack=True,
        c_comments=True,
        fields={
            "bundle_id": "__BUNDLE_ID__",
            "min_os": "__IOS_MIN_OS__",
            "simulator": "__IOS_SIMULATOR__",
        },
        test_glob="ios/UITests/**/*.swift",
        test_func=re.compile(r"func\s+(test\w*)\s*\(\s*\)"),
        results="ios/build/test-results.json",
        results_format="xcresult",
        logs=("ios/build/xcodebuild.log",),
        captures="ios/build/captures",
    ),
    Platform(
        key="android",
        label="Android",
        family="mobile",
        built_with="Kotlin, Jetpack Compose",
        # Android builds elsewhere too; this plugin's setup guide and checks are written for macOS.
        host="macOS",
        agent="android-kotlin",
        pack=True,
        c_comments=True,
        fields={
            "application_id": "__APPLICATION_ID__",
            "min_sdk": "__ANDROID_MIN_SDK__",
            "avd": "__ANDROID_AVD__",
        },
        test_glob="android/app/src/androidTest/**/*.kt",
        test_func=re.compile(
            r"@Test(?:\([^)]*\))?\s+(?:@\w+(?:\([^)]*\))?\s+)*"
            r"(?:(?:public|internal)\s+)?fun\s+(\w+)\s*\("
        ),
        results="android/app/build/outputs/androidTest-results",
        results_format="junit",
        logs=("android/build/gradle-test.log", "android/build/emulator.log"),
        captures="android/build/captures",
    ),
)

BY_KEY: Dict[str, Platform] = {platform.key: platform for platform in CATALOG}


def setup_guide(platform: Platform) -> Path:
    """What init asks and checks for a pack."""
    return ROOT / "skills" / "init" / "platforms" / (platform.key + ".md")


def spec_languages(templates: Optional[Path] = None) -> List[str]:
    """The languages that have a spec template."""
    base = (templates or ROOT / "templates") / "spec"
    return sorted(path.name for path in base.iterdir() if path.is_dir())


def load_config(repo: Path) -> dict:
    path = repo / "multipla.json"
    if not path.is_file():
        raise RepositoryError("multipla.json not found in %s" % repo)
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as error:
        raise RepositoryError("multipla.json is not valid JSON: %s" % error)
    if not isinstance(config, dict):
        raise RepositoryError("multipla.json does not contain a JSON object")
    return config


def _inside(key: str, value: object) -> bool:
    """A relative path that stays inside the folder of a platform."""
    if not isinstance(value, str) or "\\" in value or not value.startswith(key + "/"):
        return False
    return ".." not in value.split("/") and value != key + "/"


def self_described(key: str, settings: dict) -> Platform:
    """A platform without a pack, from the contract it writes in multipla.json."""
    where = "platforms.%s" % key
    if not re.fullmatch(r"[a-z][a-z0-9-]*", key):
        raise RepositoryError(
            "%s: the key of a platform is the name of its folder, in lowercase letters,"
            " digits and hyphens, starting with a letter" % where
        )
    if key in RESERVED_KEYS:
        raise RepositoryError("%s: '%s' is a reserved folder of the repository" % (where, key))
    label = settings.get("label", key)
    if not isinstance(label, str) or not label.strip():
        raise RepositoryError("%s.label must be a non-empty string" % where)
    built_with = settings.get("built_with")
    if not isinstance(built_with, str) or not built_with.strip():
        raise RepositoryError(
            "%s.built_with must say what the platform is built with, such as 'C#, WinUI 3'" % where
        )
    contract = settings["contract"]
    where += ".contract"
    if not isinstance(contract, dict):
        raise RepositoryError("%s must be a JSON object" % where)
    for name in CONTRACT_FIELDS:
        if name not in contract:
            raise RepositoryError("%s.%s is missing in multipla.json" % (where, name))
    for name in ("tests", "results"):
        if not _inside(key, contract[name]):
            raise RepositoryError(
                "%s.%s must be a path inside %s/, relative to the repository: %r"
                % (where, name, key, contract[name])
            )
    if any("**" in part and part != "**" for part in contract["tests"].split("/")):
        raise RepositoryError(
            "%s.tests: in a glob, ** must be a whole folder name, as in %s/tests/**/*.ext: %r"
            % (where, key, contract["tests"])
        )
    if "captures" in contract and not _inside(key, contract["captures"]):
        raise RepositoryError(
            "%s.captures must be a folder inside %s/, relative to the repository: %r"
            % (where, key, contract["captures"])
        )
    logs = contract["logs"]
    if not isinstance(logs, list) or not logs or not all(_inside(key, log) for log in logs):
        raise RepositoryError(
            "%s.logs must be a list of paths inside %s/, relative to the repository: %r"
            % (where, key, logs)
        )
    pattern = contract["test_name"]
    problem = "it has no group"
    test_func = None
    if isinstance(pattern, str):
        try:
            test_func = re.compile(pattern, re.MULTILINE)
        except re.error as error:
            problem = str(error)
    if test_func is None or test_func.groups < 1:
        raise RepositoryError(
            "%s.test_name must be a Python regular expression with a group that"
            " matches the name of a test (%s): %r" % (where, problem, pattern)
        )
    if contract["results_format"] not in RESULT_FORMATS:
        raise RepositoryError(
            "%s.results_format must be one of %s: %r"
            % (where, ", ".join(RESULT_FORMATS), contract["results_format"])
        )
    return Platform(
        key=key,
        label=label.strip(),
        built_with=built_with.strip(),
        test_glob=contract["tests"],
        test_func=test_func,
        results=contract["results"],
        results_format=contract["results_format"],
        logs=tuple(logs),
        captures=contract.get("captures", ""),
    )


def active_platforms(config: dict) -> List[Platform]:
    """The platforms of an app repository, in the order multipla.json lists them.

    A platform that writes a contract describes itself, even when its key has a pack:
    that is how an app takes another road on a platform the plugin already ships.
    """
    platforms = config.get("platforms", {})
    if not isinstance(platforms, dict):
        raise RepositoryError("platforms in multipla.json must be a JSON object")
    if not platforms:
        raise RepositoryError("multipla.json lists no platforms")
    active: List[Platform] = []
    for key, settings in platforms.items():
        if not isinstance(settings, dict):
            raise RepositoryError("platforms.%s in multipla.json must be a JSON object" % key)
        if "contract" in settings:
            active.append(self_described(key, settings))
        elif key in BY_KEY:
            active.append(BY_KEY[key])
        else:
            raise RepositoryError(
                "platforms.%s in multipla.json has no pack and no contract: a platform"
                " the plugin does not ship must describe itself" % key
            )
    return active


def _skills(value: object, where: str) -> List[Tuple[str, str]]:
    if not isinstance(value, list):
        raise RepositoryError("%s must be a list of skills, each with a name and a when" % where)
    skills: List[Tuple[str, str]] = []
    for index, item in enumerate(value):
        here = "%s[%d]" % (where, index)
        if not isinstance(item, dict):
            raise RepositoryError("%s must be a JSON object with a name and a when" % here)
        name, when = item.get("name"), item.get("when")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_./:-]*", name):
            raise RepositoryError(
                "%s.name must be the name of a skill as Claude Code lists it, such as"
                " 'plugin:skill': %r" % (here, name)
            )
        if not isinstance(when, str) or not when.strip() or "\n" in when or "\r" in when:
            raise RepositoryError(
                "%s.when must say in one line when the agent uses the skill: %r" % (here, when)
            )
        skills.append((name, when.strip()))
    return skills


def agent_skills(config: dict) -> Dict[str, List[Tuple[str, str]]]:
    """Platform key -> the skills its agent works with, each as (name, when).

    A skill listed for the app reaches the agent of every platform; one listed in a
    platform's entry reaches that agent only, and may say when in its own way.
    """
    shared = _skills(config.get("agent_skills", []), "agent_skills")
    result: Dict[str, List[Tuple[str, str]]] = {}
    for platform in active_platforms(config):
        own = _skills(
            config["platforms"][platform.key].get("agent_skills", []),
            "platforms.%s.agent_skills" % platform.key,
        )
        merged = dict(shared)
        merged.update(own)
        result[platform.key] = list(merged.items())
    return result


def language(config: dict, name: str, default: Optional[str] = None) -> Optional[str]:
    """A language of multipla.json: a two-letter lowercase code, or the default when absent."""
    if name not in config:
        return default
    value = config[name]
    if not isinstance(value, str) or not re.fullmatch(r"[a-z]{2}", value):
        raise RepositoryError(
            "%s must be a two-letter lowercase code such as 'en': %r" % (name, value)
        )
    return value


def _code(text: str) -> str:
    return "`%s`" % text


def render_catalog() -> str:
    lines = [
        "# Packs",
        "",
        "| Family | Platform | Key | Built with | Builds on |",
        "|---|---|---|---|---|",
    ]
    for family, family_label in FAMILIES.items():
        for platform in CATALOG:
            if platform.family == family:
                cells = [family_label, platform.label, _code(platform.key)]
                cells += [platform.built_with, platform.host]
                lines.append("| " + " | ".join(cells) + " |")
    lines += ["", "## Setup guides"]
    for platform in CATALOG:
        lines.append("- %s: %s" % (_code(platform.key), setup_guide(platform)))
    lines += [
        "",
        "## Without a pack",
        "Any other platform, or another way to build one of these, can be part of an app."
        " It writes its contract in multipla.json and the %s agent builds it: %s"
        % (_code("%s:%s" % (PLUGIN, GENERIC_AGENT)), CONTRACT_GUIDE),
        "",
        "Spec templates: %s" % ", ".join(spec_languages()),
        "",
    ]
    return "\n".join(lines)


def render_active(config: dict) -> str:
    platforms = active_platforms(config)
    skills = agent_skills(config)
    conversation = language(config, "conversation_language")
    spec = language(config, "spec_language", "en")
    lines = ["| Platform | Key | Pack | Agent | Tests | Logs |", "|---|---|---|---|---|---|"]
    for platform in platforms:
        lines.append(
            "| %s | %s | %s | %s | %s | %s |"
            % (
                platform.label,
                _code(platform.key),
                "yes" if platform.pack else "no",
                _code("%s:%s" % (PLUGIN, platform.agent)),
                _code(platform.tests),
                ", ".join(_code(log) for log in platform.logs),
            )
        )
    lines += ["", "## Agent skills"]
    for platform in platforms:
        chosen = "; ".join("%s (when: %s)" % skill for skill in skills[platform.key])
        lines.append("- %s: %s" % (_code(platform.key), chosen or "none"))
    lines += [
        "",
        "Conversation language: %s" % (conversation or "not set"),
        "Spec language: %s" % spec,
        "",
    ]
    return "\n".join(lines)


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="The platforms a multipla app can be built for.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("catalog", help="the packs the plugin ships")
    active = commands.add_parser("active", help="the platforms and languages of an app repository")
    active.add_argument(
        "repo", nargs="?", default=".", help="app repository (default: current directory)"
    )
    args = parser.parse_args(argv)
    if args.command == "catalog":
        print(render_catalog())
        return 0
    try:
        print(render_active(load_config(Path(args.repo).resolve())))
    except (RepositoryError, OSError) as error:
        print("platforms: %s" % error, file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
