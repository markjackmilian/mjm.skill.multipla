---
name: init
description: Use when starting a new multipla app repository. Asks which language to talk in and which language to write the spec in, finds out what the product is and who uses it, proposes the platforms that fit, with or without a ready pack, checks their native toolchains, scaffolds the functional spec and one native project per platform, and proves the build and test chain with a single launch scenario.
---

# multipla: init

Create an app repository where the functional spec is the only thing the platforms share. Each platform gets its own native project; acceptance scenarios with stable IDs keep them aligned.

No platform is given in advance, and none is excluded. The conversation with the user decides which platforms this product needs. For some of them the plugin ships a **pack**: a template, a setup guide and an agent that were proven beforehand. Any other platform can be chosen too: it writes its contract in `multipla.json`, the general agent builds its project, and from then on it is handled like every other.

## Rules

- Ask one question at a time. Propose a default wherever one exists; the open questions of the discovery have none.
- Keep the answers. At the end of each of steps 2 to 5, write what has been decided so far in `multipla-init.md`, in the conversation language: the two languages, the discovery as the user confirmed it, the chosen platforms, the app name and the settings. Write there the skills for the agents too. An init that is interrupted starts again from that file, not from the first question.
- From step 2 on, talk to the user in the conversation language and write the files of `spec/` in the spec language. Commands, file names and the keys of `multipla.json` stay as they are.
- Understand first. Offer no platform before the user has confirmed the discovery of step 3.
- For a platform with a pack, take everything from the catalog and from its setup guide, and do not replace them with what you know. For a platform without a pack, what you know is all there is: say so to the user.
- Never write the code of a platform yourself. A pack's project comes from its template, any other from the general agent.
- Install nothing without the user's explicit consent.
- The scaffold is valid only when the traceability check exits with 0. Do not move on before that.

## Steps

### 1. Target folder

The plugin's scripts need Python 3.9 or later. Run `python3 --version` first; if it is missing or older, say so and stop.

Read the catalog. The later steps use it:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/platforms.py" catalog
```

It lists the packs, each with its family, its key, what it is built with and the kind of machine it builds on. It gives the path of the setup guide of each pack, the path of the guide for a platform without a pack, and the languages that have a spec template. In an app repository the folder of a platform has the name of its key.

Work in the current directory, and look at what it already holds.

**It contains `multipla.json`.** An earlier init may have been interrupted. Talk in the conversation language the file names, or in the language the user writes in when it names none. Read the guide of each platform in the file, skip steps 2 to 5, and then:

- If the configuration was committed (`git log --oneline -- multipla.json` prints a commit), the repository is already set up. When `multipla-init.md` is still there, only the product and the brand are left: resume at step 12. Otherwise stop and suggest `/multipla:status`.
- If `spec/` does not exist and no platform with a pack has a folder, show the configuration, confirm it with the user, run the checks of step 6 and resume at step 8.
- If `spec/` or the folder of a platform with a pack is missing while another of them exists, the scaffold itself was interrupted. Name the folders it left, delete them only with the user's consent, run the checks of step 6 and resume at step 8.
- If `spec/` and the folder of every platform with a pack exist, run the checks of step 6 and make sure the spec is in the spec language, as step 8 says. Then resume at step 9 when a platform without a pack has no `CLAUDE.md` in its folder yet, which is the last thing its bootstrap writes, and at step 10 otherwise.

**It contains `multipla-init.md` and no `multipla.json`.** An earlier init stopped before the configuration was written. Read the file, tell the user what it holds and ask whether it still stands. Then resume at the first of steps 2 to 6 it has no answer for, reading the guide of each chosen platform if the platforms are already chosen.

**The first line of `multipla-init.md` names `/multipla:port`.** The product comes from an existing app that is being ported, and the folder `port/` belongs to that port: leave it alone and out of every commit. What the file calls confirmed is an answer. What it calls a proposal is a default: ask for it in its own step, the platforms in step 4. Whenever you write the file again, keep its first line, the proposals not asked yet and the brand values. In step 12 write the brand values the file holds in `spec/brand/tokens.json` and show them, instead of asking for them. At step 13 show the matrix and go back to `/multipla:port`: offer no first feature.

**It contains `spec/` and no `multipla.json`.** Say the folder is not empty and ask for another one.

### 2. Languages

Ask two questions, the first one in the language the user has been writing in:

1. **Conversation language.** The language you and the user talk in, here and in every later `/multipla` command. Default: the language the user is writing in.
2. **Spec language.** The language the files in `spec/` are written in. Default: the conversation language. Say that the two can differ: the spec is what everyone who works on the product reads, now and later, so a team may talk in one language and keep the spec in another. A language without a spec template starts from the English one, and step 8 translates it.

Record each as a two-letter lowercase code, such as `en` or `it`. Switch to the conversation language as soon as it is chosen.

### 3. Discovery

Find out what the user wants to build before any platform is mentioned. Ask open questions in plain words, one at a time, and skip what the user has already told you. Use no technology names. You need to know:

- **The product.** What it is, in a sentence or two, and which problem it solves.
- **The people.** Who uses it: the public, the customers of a business, or the people inside one organisation.
- **The moment.** Where they are when they use it: on the move and for a short time, seated and for a long time, or both.
- **The work.** What they do most: look something up, capture something quickly, write or edit a lot, keep many things in view at once.
- **The devices.** What these people already have in their hands and on their desks, and whether one kind of device must be covered from the first release.
- **The device's part.** What the product needs from the device, for example the camera, notifications, the position, files, a keyboard, several windows, or working without a connection.

Stop asking when you can say which kinds of device fit and why. Then tell the user in a few lines what you understood, and ask them to confirm or correct it. Go on only after they confirm.

### 4. Proposal

Propose two or three setups, the one you recommend first. A setup is a set of platforms: one platform, a whole family such as mobile or desktop, or more than one family. Build the setups from what the discovery said, not from the list of packs. For each setup say:

- its platforms, each with whether it has a pack;
- why it fits, in the words the user used in the discovery;
- what it costs: every platform adds a toolchain to install, minutes to every test run and one more agent to every change;
- what it leaves out, and which of the people from the discovery that affects.

Say what the difference between the two kinds of platform means, once and in plain words:

- **With a pack**, the project comes from a template that was proven beforehand, and the conventions of the platform are already written.
- **Without a pack**, the platform gets the same spec, the same scenarios and the same matrix, but its project is generated now and proven only by the launch scenario. The first green can take more attempts, and the code grows more idiomatic as the platform's conventions grow.

A platform can be chosen only if this machine can build and test it. For a pack, the catalog's **Builds on** column says which kind of machine that is. For a platform without a pack, judge it yourself and say what you based it on; a desktop app, for example, is usually built on the system it runs on. Say which platforms of each setup cannot be built here, and why.

The platforms are also chosen once. Adding one to an existing repository is not possible yet: say so whenever the platforms that can be chosen are fewer than the product needs.

The user decides: they take a setup, or name their own set of platforms. They may also ask for another way of building a platform that has a pack; that platform is then one without a pack. Then:

- **Every platform of their choice can be built here.** Those are the chosen platforms.
- **Some cannot.** Say so plainly. Ask whether to start with the others, when those are a product on their own, such as the phone app of a product that also wants a desktop one. If the user agrees, those are the chosen platforms. If they do not, or the others are not a product on their own, stop. Create nothing.
- **None can.** Say so and stop. Create nothing.

When you stop here, `multipla-init.md` stays: tell the user it holds their answers for another machine or another day.

The chosen platforms are always ones this machine can build and test. If they leave out something the discovery said was needed, tell the user once, then accept their answer.

### 5. Settings

Read the guide of each chosen platform, at the path the catalog gives: the setup guide of its pack, or the one guide for a platform without a pack. Then ask, in this order:

1. **App name.** It must contain at least one Latin letter and must not start with a digit. It may contain only letters, digits, spaces, hyphens, underscores, dots and straight apostrophes.
2. **Identifier.** Ask once for one reverse-DNS identifier, such as `com.example.app`, and use it for every chosen platform that needs an identifier. It must follow the rule of each of their guides. Propose a form that every platform accepts: at least two dot-separated segments, each starting with a letter and containing only letters and digits. Ask for a separate identifier for one platform only if the user wants one.
3. **Each platform's other settings**, as its guide lists them under **Settings**, with the defaults given there.
4. **Skills for the agents.** The platform agents have a work cycle of their own: the test first, then the smallest code that passes it. Ask whether they should also work with skills the user already has and likes to work with, for example one that sets how tests and code are written, or one that knows the toolkit of a platform. The default is none. This plugin prescribes no such skill and needs none. For each skill the user names:
   - find its exact name among the skills available in this session; a skill that comes from a plugin is named `plugin:skill`. If it is not there, say so and do not record it: an agent cannot use a skill that is not installed;
   - agree in one line when the agent uses it;
   - ask whether it is for every agent or for the agent of one platform.

   Say once what a skill does not change: what an agent may read and write, the spec, when a scenario is done, and who commits. The list can be changed later by editing `multipla.json`; the agents get it again at every run.

Every chosen platform now has its key. If the folder already holds a directory named after one of them, say so, and go on only when the user has moved it or picked another folder.

### 6. Toolchain check

Run the checks each chosen platform's guide gives under **Toolchain**. Show the result as one list, platform by platform.

If something is missing, stop and say how to install it. Continue only when every check passes.

If a guide says its platform cannot be built or tested on this machine, that platform is no longer chosen. Go back to the end of step 4 with the platforms that are left: ask the user whether to go on with them, and stop if they do not agree or if none is left. If the user has to restart Claude Code to fix it, tell them that `multipla-init.md` holds their answers and that `/multipla:init` in this folder resumes from here.

### 7. Configuration

Write `multipla.json`:

```json
{
  "name": "<app name>",
  "conversation_language": "<code>",
  "spec_language": "<code>",
  "agent_skills": [
    { "name": "<skill name>", "when": "<one line>" }
  ],
  "platforms": {
    "<platform key>": { "<field>": "<value>" }
  }
}
```

Under `platforms` write one entry per chosen platform and no other, each as its guide shows under **Configuration**. The entry of a platform without a pack carries its `contract`, which you decide as that guide says.

`agent_skills` lists the skills for every agent; leave it out when the user chose none. A skill for the agent of one platform goes in that platform's entry, under an `agent_skills` of the same form.

Then tell the user what the file says, in plain words, not as JSON: the name, the two languages, each platform with what it is built with and tested with, the skills for the agents, and the result of the toolchain check. The paths and patterns of a contract are yours to decide; do not read them out. Wait for the user's yes before the scaffold: it is the last moment before the files of the project are created.

### 8. Scaffold

Run `git init` if the folder is not a git repository yet, then:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/scaffold.py" .
```

If it exits with 2, show the message, correct `multipla.json` with the user and run it again. It checks the whole configuration before it writes anything. Only a disk error can leave some folders behind: name them and delete them only with the user's consent before running it again.

It creates `spec/` and the folder of every platform with a pack, and a `CLAUDE.md` in the repository that sends every later request to the right skill; one that was already there is kept and completed. A line that starts with `to bootstrap:` names the platforms without a pack, which step 9 creates.

If it prints a line that starts with `spec template:`, the spec language is not one of the catalog's spec templates and the files in `spec/` are in English. Translate them into the spec language now, before anything is committed: the text of `spec/product.md` and of the feature file, with its section titles and the word that opens each line of a scenario. Keep as they are the file names, `# F-001`, `### SC-001` and every identifier in backticks, and leave `spec/brand/tokens.json` alone.

### 9. Bootstrap

List the platforms, with the agent of each:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/platforms.py" active .
```

This step is for every platform whose **Pack** column says `no`; skip it when there is none. Start the agent of each of them, all in the same message so they run in parallel. Give each this brief and nothing else:

```
Repository: <absolute path>
Platform: <platform key>
Skills: <the skills the platform list gives for this platform, or "none">
Bootstrap: yes
Implement: SC-001
Changed: none
Removed: none
Read: spec/features/<file>, spec/product.md, spec/brand/tokens.json
```

The same brief serves again whenever a bootstrap has to be repeated: the agent completes what is already in its folder.

Wait until every agent has reported, then:

- **A value of the contract could not be kept** (a `contract:` line under `Notes`). The agent built with the value it reports. Write that value in `multipla.json` yourself and show the user the change. The agent never edits that file, and no new run is needed.
- **A skill could not be used** (a `skill:` line under `Notes`). The agent worked without it. Tell the user which one, and ask whether to go on as it is, or to install it and start that agent again with the same brief.
- **Toolchain failure** (a `toolchain:` line under `Stopped`). Show the user the failure and wait until it is resolved, then start that agent again with the same brief.
- **Stopped on `SC-001`.** Show the user what the agent tried and the failure, and decide together:
  - try again, with the same brief;
  - build the platform with something else: delete its folder with the user's consent, settle its settings, its toolchain and its contract again as steps 5 to 7 say, for this platform only, then start its agent with the same brief. Do not run the scaffold again: the spec and the other platforms are already there;
  - go on without it: take its entry out of `multipla.json` and delete its folder with the user's consent. If it was the only platform, there is no app left to create: say what the folder still holds and stop.

Tell the user which tools each agent listed under `Notes`: they are what this platform needs on a machine from now on.

### 10. Prove the chain

List the test command and the logs of each platform:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/platforms.py" active .
```

Run the test command of every platform, then the traceability check:

```bash
python3 "${CLAUDE_PLUGIN_ROOT}/scripts/traceability.py" .
```

The first run compiles everything and starts the devices the tests run on. Run the test commands in the background, all together, and wait for every one to finish; a foreground command is cut off after 10 minutes.

The check must exit with 0 and show `SC-001` passing on every platform. If it does not, this is a toolchain problem and not a feature problem: read that platform's logs and explain the cause to the user. Fix what belongs to the machine with the user. What belongs to the project of a platform without a pack goes back to its agent, with the brief of step 9. If a test command fails before writing its log, read the command's own output first.

### 11. First commit

Add only what belongs to the app, since the folder may hold unrelated files: the configuration, the spec, the report and the folder of each chosen platform. Leave `multipla-init.md` out of every commit.

```bash
git add multipla.json CLAUDE.md spec trace <platform key> <platform key>
git commit -m "chore: scaffold multipla app"
```

### 12. Product and brand

Guide the user through `spec/product.md`, one section at a time: purpose, glossary, data model. Do not ask again what the discovery already answered: draft each section in the spec language from the discovery, which `multipla-init.md` holds when this conversation does not, then show the draft and ask what to change. When there is no discovery at all, ask. Use plain words, no technology names and no platform names.

Then review `spec/brand/tokens.json` with the user: the four colors in light and dark, and the typography family. Commit:

```bash
git add spec
git commit -m "spec: product and brand"
rm -f multipla-init.md
```

The last command removes the notes of this init: `spec/product.md` and `multipla.json` now hold what they were for.

The platform agents apply the brand tokens when they implement the first feature. Later brand changes go through `/multipla:feature`.

### 13. Next step

Show the matrix from `trace/report.md`. Tell the user that from now on they can say what they want in their own words, a new behaviour, a change or something that is wrong, and offer to start with the first real feature through `/multipla:feature`.
