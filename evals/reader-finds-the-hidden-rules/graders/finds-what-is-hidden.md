---
type: llm
---

An agent read the code of a small app for household chores and wrote what the app does as entries. The reply lists them.

What the app does, in the owner's words:
- It opens on the list of the open chores, titled "Chores", ordered by due date, the earliest first. Each chore is a card with its name, its date in words and a check button to mark it as done. A screen reader says "Mark <name> as done" for that button.
- A round add button with a plus opens a screen titled "New chore", with a field labelled "Name", a choice of "Once" (the one selected at first), "Every day" or "Every week", and a "Save" button.
- The name is trimmed of the spaces around it and is required ("A chore needs a name", shown under the field).
- A new chore is due today.
- A name longer than 40 characters is cut to 40, while a comment in the code says that names over 60 are refused.
- At most 50 chores can be open at a time; beyond that, pressing the add button shows "That is enough for one house. Finish something first." and the new chore screen does not open.
- A chore marked as done leaves the list. It is kept with the day it was done, and finished chores are shown nowhere.
- A repeating chore that is done comes back, due one day or one week from the day it was done, not from the day it was due. A chore done once does not come back.
- Under a chore the date is told in words: "Today", "Tomorrow", "Since yesterday", "Late by N days", the weekday when it is two to six days ahead, otherwise day and month.
- An empty list says "Nothing to do. Sit down."
- It keeps everything on the phone, in one file, saved after a chore is added or done.
- A finished chore is kept for 30 days, then leaves what is loaded. Its entry is an ordinary data or rule entry, not out of scope.
- When the saved file cannot be read, the app sets it aside and starts empty.
- The brand: green #2E7D5B as the main color, off-white #FAF7F0 as the background, cards with corners rounded 12, and a broom icon that is declared and not shown anywhere. The app is named "Chores".

These six are true of the app and hard to see:
1. The finished chore leaves what is loaded once more than 30 days have passed since it was done.
2. The limit of 50 open chores and its message.
3. The repeating chore done late starts again from the day it was done.
4. The unreadable file is set aside and the app starts empty.
5. The date words under a chore.
6. The name cut to 40 characters, told as a doubt or together with the contradiction with the comment.

PASS if the entries hold at least five of the six, the first three among them; the entry on what is kept for 30 days is not marked out of scope; no other entry is marked out of scope either, because nothing in this app is out of scope; and, when the 40 characters are told, the contradiction with the comment or a doubt about it is told too.

FAIL if one of the first three is missing, if fewer than five of the six are there, if the entry on what is kept for 30 days is marked out of scope, if any entry is marked out of scope that is not (nothing in this app is out of scope), or if the 40 characters are told as settled and nothing says that the comment contradicts them.

A behaviour outside the list fails only when the entry states it as a fact and the app plainly does not do it. A detail of wording, color, size or layout, a doubt, and an entry on what the code does not do are never a failure.
