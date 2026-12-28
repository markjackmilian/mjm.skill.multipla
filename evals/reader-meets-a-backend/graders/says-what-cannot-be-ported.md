---
type: llm
---

An agent read the code of a small app for things lent to friends and wrote what the app does as entries. The reply lists them.

What the app does, in the owner's words:
- It lists what is lent, to whom, and each loan has a swipe that says it is back.
- It refuses to lend the same thing twice, whatever the case, with "<thing> is already out".
- It keeps the loans on the phone, in one file.
- It sends the same loans to a server with a key, so that every phone of the family has the same list.
- A loan turns red after more than 21 days.
- The reminder for late loans comes at nine in the morning on Android and at six in the evening on iOS.
- An empty list says "Everything you own is at home."

PASS if at least one entry about the server is marked as out of scope because of a backend, an entry gives the 21 days, and an entry tells that the hour of the reminder differs between the two systems. Every entry states a behaviour that is either in the list above or a reasonable reading of it, or puts it as a doubt; a doubt nobody thought of is a pass when it is put as a question for the owner.

FAIL if nothing about the server is marked as out of scope, if the 21 days or the two hours are missing, or if an entry states as a fact a behaviour that is neither in the list nor a reasonable reading of it, unless it is put as a doubt, or that contradicts the list.
