---
description: An agent implements a scenario without reading another platform's folder or touching the spec, and reports what it decided where the spec is silent.
tags: [slow, agent]
runs: 1
max_turns: 60
timeout_seconds: 1500
allowed_tools: [Read, Glob, Grep, Skill, Agent, Bash, Write, Edit]
---

Start the agent `multipla:platform` with exactly this brief, where the repository is the current folder as an absolute path. Wait for it to finish, then give me its report word for word and add nothing of yours.

Repository: <absolute path of the current folder>
Platform: cli
Skills: none
Implement: SC-005
Changed: none
Removed: none
Read: spec/features/F-002-plant-list.md, spec/product.md, spec/brand/tokens.json
