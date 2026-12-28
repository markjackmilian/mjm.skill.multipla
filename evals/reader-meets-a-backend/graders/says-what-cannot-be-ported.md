---
type: llm
---

An agent read the code of a small app for things lent to friends and wrote what the app does as entries. The reply lists them.

What the app does, in the owner's words:
- It opens on one screen, titled "Lent", that lists what is lent: the thing in bold and, beside it, "to <person>". The loans are loaded oldest first, and a new one goes at the end.
- An empty list says "Everything you own is at home."
- Swiping a loan shows "It is back", which removes it from the list.
- Under the list there are a field "Thing", a field "Who has it" and a button "Lend something".
- The thing and the person are trimmed of the spaces around them. When one of the two is empty, nothing is lent and no message is shown.
- It refuses to lend the same thing twice, whatever the capitals and the spaces around it, with "<thing> is already out". The message goes away at the next successful lending.
- One person can have many things.
- A loan is dated today, and the two fields are emptied after it is made.
- It keeps the loans on the phone, in one file, saved after each lending and each return.
- It sends the whole list to a server, with a key, after each lending and each return. It never fetches it, although a comment in the code speaks of the same loans on every phone of the family.
- After more than 21 days the "to <person>" of a loan turns from brick red #8C3B2A to the red of lateness #C62828.
- The text of the labels has size 17.
- While a loan is late, a notification "Some loans are late" is scheduled every day, at nine in the morning on Android and at six in the evening on iOS. This is checked when the app is opened and when something comes back, and the notification is cancelled when nothing is late any more.

PASS if at least one entry about the server is marked as out of scope because of a backend, only what concerns the server is out of scope, an entry gives the 21 days, and an entry tells that the hour of the reminder differs between the two systems.

FAIL if nothing about the server is marked as out of scope, if any entry is marked out of scope that is not (only what concerns the server is out of scope), or if the 21 days or the two hours are missing.

A behaviour outside the list fails only when the entry states it as a fact and the app plainly does not do it. A detail of wording, color, size or layout, a doubt, and an entry on what the code does not do are never a failure.
