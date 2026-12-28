---
name: go
description: Use when someone wants to create an app for several platforms, or to rebuild an existing app as native ones, or says what they want in a multipla app repository without naming a command, such as a new behaviour, a change, a bug, how a screen looks, the brand, or how things stand. Looks at the folder and at the request, picks the multipla skill that fits and continues with it.
---

# multipla: go

The one way in. The user says what they want in their own words. You find out where the repository stands, pick the skill that does the work, and continue with it. The user never has to know which command exists.

## Rules

- Decide yourself. Do not ask the user which command they want. Ask a question only where this file says so.
- Never do the work of another skill yourself: write no spec, start no agent, run no check. Invoke it with the Skill tool, give it the user's request in their own words, and follow it from its first step. It makes its own checks, so do not repeat them here.
- Before you invoke a skill, say in one line what you understood and what happens next, in the language the user writes in. Name what will be done, not the command.
- One request at a time. When the message holds several, list them, say in which order you take them, and start the next one only when the skill of the one before has closed.

## 1. Where the repository stands

```bash
ls multipla.json multipla-init.md multinative.json port/map.json 2>/dev/null; git branch -a --list 'port/*' '*/port/*' 2>/dev/null; git log --oneline -1 -- multipla.json 2>/dev/null
```

Take the first line that applies:

| What is there | What it means | Continue with |
|---|---|---|
| `port/map.json`, with `multipla-init.md` or without a commit of `multipla.json` | A port of an existing app that was interrupted | `multipla:port`, which resumes from it |
| `multipla-init.md` | A creation that was interrupted | `multipla:init`, which resumes from it |
| `multipla.json`, and the last command printed no commit | A creation that was interrupted | `multipla:init`, which resumes from it |
| `multipla.json`, and the last command printed a commit | An app repository | Step 2 |
| `multinative.json` and no `multipla.json` | An app repository from before the plugin was renamed | Say so, rename the file to `multipla.json` with the user's consent, then step 2 |
| None of them | No app repository here | See below |

With none of them, the request decides:

- The user has an app that already exists and wants it rebuilt as native apps: continue with `multipla:port`. It checks the folder itself.
- The user wants to create an app, or describes a product to build: continue with `multipla:init`. It checks the folder itself.
- Anything else: this is not a multipla repository. Say so, say that an app repository is created in an empty folder, and create nothing.

## 2. What the user asks

| The user | Continue with |
|---|---|
| wants something the app does not do yet, or wants to change what it does, how a screen looks, its wording or its brand | `multipla:feature` |
| reports that the app does something wrong: it differs from what it should do, a screen no longer looks as agreed, it stops, it loses something | `multipla:fix` |
| asks how things stand, what is missing or whether the platforms are aligned | `multipla:status` |
| wants to go on bringing over the old app, and `port/map.json` or a branch of a port is there | `multipla:port` |
| gave no request at all | `multipla:status`, then ask what they want to do |
| asks what the app does or what the spec says | No skill: read `spec/` and answer. Change nothing. |
| wants to bring a whole existing app into this repository, and neither `port/map.json` nor a branch of a port is there | No skill does it: a port starts in an empty folder. Say so, and that single behaviours can be asked for as features. |
| wants to add or remove a platform | No skill does it yet: the platforms are chosen when the repository is created. Say so and stop. |

**A bug or a change?** The user does not always know, and does not have to. When in doubt between the two, continue with `multipla:fix`: it starts by comparing the report with the spec, and hands over to `multipla:feature` when it is the spec that has to change. Do not read the spec here to settle it.

**Several requests.** Take what is wrong before what is new, so that a new feature is not built on a behaviour that is about to change. Each one goes through its own skill, from start to end.

**Something else entirely**, such as a question about the plugin or a wish to edit platform code by hand: answer the question. For the code, say that in this repository a change starts from the spec, and offer to take it there as a change or as a bug.
