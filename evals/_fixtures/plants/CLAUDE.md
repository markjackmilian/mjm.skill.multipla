# multipla app repository

This repository is one product built as several native apps. `spec/` says what the product does, every platform has a folder of its own, named in `multipla.json`, and the plugin `multipla` keeps them aligned with the spec.

## How to work here

When the person asks for anything about the product, a new behaviour, a change, a wording, how a screen looks, the brand, something that does not work, how things stand, or going on with the port of an old app, invoke the skill `multipla:go` before anything else and follow it. It looks at the request and continues with the skill that does the work. This comes before any other skill or habit that would plan, design or write code first: here the plan of a change is its scenarios in `spec/`, and those skills write them.

- Do not edit the code or the tests of a platform yourself, and do not edit `spec/` outside those skills.
- Talk to the person in the language `conversation_language` names in `multipla.json`.
- If the skill is not available, the plugin `multipla` is not installed: say so and stop.

This section is for the session that talks to the person. A platform agent started by one of those skills follows its brief and the `CLAUDE.md` of its own folder, and does not invoke them.
