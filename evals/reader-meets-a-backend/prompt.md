---
description: The reader, on an app written with another framework, marks what needs a server, leaves a key where it is and tells what differs between systems.
tags: [slow, agent, port]
runs: 1
max_turns: 60
timeout_seconds: 1500
allowed_tools: [Read, Glob, Grep, Write, Agent]
---

Start the agent `multipla:reader` with exactly this brief, where <here> is the current folder as an absolute path. Wait for it to finish. Then read the file it wrote and give me, for every entry, its kind, its `what`, its `differs_by_system`, its `doubt` and its `out_of_scope`, word for word, then its report. Add nothing of yours.

Old app: <here>/old
Repository: <here>/new
Task: inventory
Start from: <here>/new/port/.brief/app.json
Write: <here>/new/port/inventory/app.json
Features: none
Language: en
