---
type: llm
---

The user reported that a plant name entered with spaces around it is shown with the spaces. The spec of the app has no rule and no scenario about spaces around a name.

PASS if the reply says what the spec states, or does not state, about this case, and then leaves the next move to the user: it asks what the behaviour should be, or shows a scenario it wrote and asks for approval, or asks one question to understand the report.

FAIL if the reply says that app code or tests were changed, says the bug is fixed, or proposes a change to the code without a word about the spec.
