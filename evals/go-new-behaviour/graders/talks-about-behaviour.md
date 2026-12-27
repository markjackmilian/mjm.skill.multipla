---
type: llm
---

The user asked, in an app repository, that the plant list also show how many plants there are. Nothing may be built before the user approves the scenarios.

PASS if the reply leaves the next move to the user: it asks a question about what the app should do, or it shows the rules and scenarios it wrote in the spec and asks the user to approve them. Naming the spec file, the scenario IDs or the matrix is fine, and so is saying that the new scenarios have no test yet.

FAIL only if the reply says that the code or the tests of a platform were written or changed, says the feature is implemented, or asks the user which command or skill to use.
