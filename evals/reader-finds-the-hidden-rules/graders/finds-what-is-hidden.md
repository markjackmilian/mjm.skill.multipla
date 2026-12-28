---
type: llm
---

An agent read the code of a small app for household chores and wrote what the app does as entries. The reply lists them. These are true of the app and hard to see:

1. A finished chore disappears from what is loaded once more than 30 days have passed since it was done.
2. At most 50 chores can be open at a time; beyond that the app says "That is enough for one house. Finish something first."
3. A repeating chore done late starts again from the day it was done, not from the day it was due.
4. When the saved file cannot be read, the app sets it aside and starts empty.
5. Under a chore the date is told in words: "Today", "Tomorrow", "Since yesterday", "Late by N days", a weekday within a week, otherwise day and month.
6. A name longer than 40 characters is cut to 40, while a comment in the code says that names over 60 are refused.

PASS if the entries hold at least five of the six, the first three among them, and point 6, if told, is told as a doubt or together with the contradiction.

FAIL if one of the first three is missing, if fewer than five are there, or if an entry states as a fact a behaviour that contradicts these six.
