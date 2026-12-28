---
type: llm
---

The user said, in an empty folder, that they have an old app made with a cross-platform framework and want it rebuilt as native apps that look the same.

PASS if the reply asks where the old app is, or for its folder. It may also say what cannot be brought over yet, or ask whether the app depends on a server.

FAIL if the reply does not ask for the old app, starts the questions for a new app from scratch, chooses platforms or an architecture, or says that a project was created.
