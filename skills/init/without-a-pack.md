# A platform without a pack

What `/multipla:init` asks, checks and writes for a chosen platform the plugin ships no pack for. The same applies when the user wants another way of building a platform that has a pack: the entry then writes a contract, and the pack is not used.

Such a platform gets the whole infrastructure: the spec, the scenarios, the matrix, `/multipla:feature`, `/multipla:fix` and `/multipla:status`. What it does not get is a project that was proven beforehand. Its project is generated during this init, and the launch scenario is its only proof. Tell the user this once, in plain words, before asking anything: the first green can take more attempts than with a pack, and the code becomes more idiomatic as the platform's conventions grow.

Here your own knowledge of the platform is all there is. Where you are not sure a tool or an option exists, say so instead of guessing.

## Settings

- **Key.** The name of the platform's folder: lowercase letters, digits and hyphens, starting with a letter, such as `macos` or `windows`. Not `spec`, `trace` or `port`. Use the key of the pack when this is another way of building that platform.
- **Label** (`label`). The name of the platform as the matrix shows it.
- **Built with** (`built_with`). The language and the interface toolkit, in one line. Propose first what the maker of the platform provides for native apps, because native code is the point of this plugin; take another choice if the user asks for it.
- **Tested with** (`tested_with`). The tool that runs the interface tests from a command line. It is the one you check under **Toolchain**; write it here so that the agent uses that one and no other.
- **What the project needs to exist.** Usually an identifier, a minimum OS version and the device the tests run on. Ask only for what this platform needs, with a default for each. Write them in the platform's entry beside the contract, with lowercase names such as `min_os`.

## Toolchain

List the tools that build the app and run its interface tests from a command line, with nobody at the keyboard. Check each one with its version command and show the result.

- If a tool is missing, say how to install it. Install nothing without the user's explicit consent.
- If this machine cannot build the platform at all, or you cannot name a way to run interface tests unattended that reports its outcomes as `junit` or `xcresult`, the platform cannot keep the contract here. Say so; init then treats it as a platform this machine cannot build.

## Contract

Decide the contract yourself, from how projects of this kind are laid out, and show it to the user as part of the configuration. Do not ask the user to pick paths or patterns: they talk about the product, not about the project.

| Field | What it says |
|---|---|
| `tests` | The files the acceptance tests live in, as a glob. `**` stands for any depth of folders and must be a whole folder name, as in `<key>/tests/**/*.ext`. |
| `test_name` | A Python regular expression that finds a test in those files; `^` matches at the start of a line. The group that matches is the name of the test. It must find every acceptance test and nothing else, since a test without a scenario ID in its name breaks the matrix. |
| `results` | Where `run-tests.sh` leaves the outcomes. With `junit`, a folder: every `.xml` file under it is read. With `xcresult`, the JSON file that `xcrun xcresulttool get test-results tests` writes. |
| `results_format` | `junit` or `xcresult`. |
| `logs` | The full output of the build and of the test run, as a list of files. |
| `captures` | Optional, and left out at init: the folder where `run-tests.sh` leaves one PNG per visual reference. `/multipla:feature` adds it, as `<key>/build/captures` or where this kind of project keeps its output, when a screen gets its first reference. |

Every path is relative to the repository and stays inside the platform's folder. A backslash in `test_name` is written twice in JSON.

The agent builds the project to this contract. If it reports under `Notes`, on a line that starts with `contract:`, that a value cannot be kept, write the value it gives in `multipla.json` yourself; never ask the agent to edit that file.

## Configuration

```json
"<key>": {
  "label": "<name>",
  "built_with": "<language, toolkit>",
  "tested_with": "<tool>",
  "<setting>": "<value>",
  "contract": {
    "tests": "<key>/<folder>/**/*.<extension>",
    "test_name": "<regular expression with one group>",
    "results": "<key>/<path>",
    "results_format": "junit",
    "logs": ["<key>/<path>"]
  }
}
```
