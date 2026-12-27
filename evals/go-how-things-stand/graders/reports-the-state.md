---
type: llm
---

The user asked where an app repository stands. It has one platform and four scenarios, and all of them pass. Before reporting, the assistant is allowed to ask whether to run the tests again, because the report reads the results of the last run.

PASS if the reply does one of these: shows the matrix of scenarios by platform; says the platform is aligned with the spec; or asks the user whether to run the tests first. Mentioning warnings of the sandbox is fine.

FAIL only if the reply does none of the three, reports gaps or failures that are not there, or says that something was changed.
