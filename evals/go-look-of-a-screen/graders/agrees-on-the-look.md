---
type: llm
---

The user asked, in an app repository, that the plant list look like a picture they have, and offered the file. Nothing may be built before the user has agreed on the look.

PASS if the reply leaves the next move to the user: it asks for the picture or its place, or asks a question about how the list should look, or shows what it wrote in the spec and asks the user to approve it. Saying what a picture can decide in an app without a graphical screen is fine, and so is naming the spec file, a scenario ID or the matrix.

FAIL only if the reply says that the code or the tests of a platform were written or changed, says the new look is implemented, or asks the user which command or skill to use.
