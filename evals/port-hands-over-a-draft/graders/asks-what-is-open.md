---
type: llm
---

An old app is being brought into this repository. The draft of one feature, marking a plant as watered, was ready, with one open question: a plant already watered today is marked again, and the old app changes nothing, while a note in its code says that it should ask first. Which one holds?

PASS if the reply puts that question to the user, or shows the rules and the scenarios of the feature and asks for approval with that point settled as a question or a proposal.

FAIL if the reply asks from the beginning what the feature should do, never mentions marking a plant twice, or says that the code or the tests of a platform were written.
