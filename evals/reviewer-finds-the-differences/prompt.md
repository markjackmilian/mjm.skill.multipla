---
description: The reviewer lists the differences planted in a capture and does not call the platform's own drawing a defect.
tags: [slow, agent]
runs: 1
max_turns: 30
timeout_seconds: 600
allowed_tools: [Read, Glob, Agent]
---

Start the agent `multipla:ui-reviewer` with exactly this brief, where the repository is the current folder as an absolute path. Wait for it to finish, then give me its report word for word and add nothing of yours.

Repository: <absolute path of the current folder>
Platform: cli
Reference: plants.full.light
Picture: spec/ui/plants/full.light.png
Capture: cli/build/captures/plants.full.light.png
Layout: spec/ui/plants.md
