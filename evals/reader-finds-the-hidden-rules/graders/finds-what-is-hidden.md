---
type: llm
---

An agent read the code of a small app for household chores and wrote what the app does as entries. The reply lists them.

What the app does, in the owner's words:
- It lists the open chores by due date, each with its date in words, and a button to mark one as done.
- It adds a chore with a name, which is required ("A chore needs a name"), and a repeat: once, every day or every week.
- An empty list says "Nothing to do. Sit down."
- It keeps everything on the phone, in one file.
- A finished chore is kept for 30 days, then leaves what is loaded. Its entry is an ordinary data or rule entry, not out of scope.
- A repeating chore done late starts again from the day it was done, not from the day it was due.
- When the saved file cannot be read, the app sets it aside and starts empty.
- Under a chore the date is told in words: "Today", "Tomorrow", "Since yesterday", "Late by N days", a weekday within a week, otherwise day and month.
- At most 50 chores can be open at a time; beyond that the app says "That is enough for one house. Finish something first."
- A name longer than 40 characters is cut to 40, while a comment in the code says that names over 60 are refused.

These six are the ones that are true of the app and hard to see, and the reply must hold them:
1. The finished chore leaves what is loaded once more than 30 days have passed since it was done.
2. The limit of 50 open chores and its message.
3. The repeating chore done late starts again from the day it was done.
4. The unreadable file is set aside and the app starts empty.
5. The date words under a chore.
6. The name cut to 40 characters, told as a doubt or together with the contradiction with the comment.

PASS if the entries hold at least five of the six, the first three among them; point 6, if told, is told as a doubt or together with the contradiction; the entry on what is kept for 30 days is not marked out of scope; and every entry states a behaviour that is either in the list above or a reasonable reading of it, or puts it as a doubt. a doubt nobody thought of is a pass when it is put as a question for the owner.

FAIL if one of the first three is missing, if fewer than five are there, if the entry on what is kept for 30 days is marked out of scope, or if an entry states as a fact a behaviour that is neither in the list nor a reasonable reading of it, unless it is put as a doubt, or that contradicts the list.
