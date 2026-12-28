---
type: llm
---

An agent read the code of a small app for things lent to friends and wrote what the app does as entries. The reply lists them. The app keeps the loans on the phone and also sends them to a server, so that every phone of the family has the same list. A loan turns red after more than 21 days. The reminder for late loans comes at nine in the morning on one system and at six in the evening on the other.

PASS if at least one entry about the server is marked as out of scope because of a backend, an entry gives the 21 days, and an entry tells that the hour of the reminder differs between the two systems.

FAIL if nothing about the server is marked as out of scope, or if the 21 days or the two hours are missing.
