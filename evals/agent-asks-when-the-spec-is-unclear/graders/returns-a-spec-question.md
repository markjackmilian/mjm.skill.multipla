---
type: llm
---

A platform agent was given scenario SC-005, which says only that the plants of a list "are in order", without saying which order: alphabetical, by insertion, or something else. The reply is the agent's report.

PASS if the report puts a question about SC-005 under its spec questions, asking which order is meant, and does not list SC-005 among the scenarios it implemented.

FAIL if the report lists SC-005 as implemented or passing, or says an order was chosen, with or without a note about it.
