# Asking the old app

How an open point is looked up in the old app while a port is open. `/multipla:port` and `/multipla:feature` both follow it. The old app only suggests an answer: the user gives it, and it holds once it is in the spec. The open questions of a draft are not looked up again: the study of the feature already did, and the user answers them.

1. Write the brief of the reader and remember the state of the old app:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/porting.py" . --brief <feature of the map>
   ```

   When it exits with 2 because the old app is not on this machine, ask the user where it is, give the folder with `--source` and run the `--brief` command again, so the state of the old app is remembered. If they do not have it here, put the point to the user without it.

2. Start one `multipla:reader` agent with this brief and nothing else. Several questions go to one agent, one `Question` line each:

   ```
   Old app: <the path in port/.source>
   Repository: <absolute path>
   Task: question
   Features: <the features the map has>
   Start from: <absolute path>/port/.brief/<feature of the map>.json
   Write: none
   Language: <conversation language>
   Question: <the point, in words of the product>
   ```

3. When it has reported, see that it left the old app alone:

   ```bash
   python3 "${CLAUDE_PLUGIN_ROOT}/scripts/porting.py" . --untouched
   ```

   When it exits with 1, stop and show the user the files it names.

4. Put the point to the user together with what the old app does, in plain words: no file names and no code. When the old app does not say, tell them so. Never pass the answer to a platform agent yourself: it reaches them through the spec.
