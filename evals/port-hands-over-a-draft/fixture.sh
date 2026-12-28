#!/bin/bash
# An app repository in the middle of a port: its map, one feature decided, and its draft.
set -eu
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$here/../_fixtures/app-repo.sh"
porting="$plugin/scripts/porting.py"

git switch -q -c port/plants
# A run cannot reach the folder of the plugin: the old app goes beside the folder of the run.
mkdir ../old-app
cp -R "$here/../_fixtures/old-plants/." ../old-app/
python3 "$porting" . --source ../old-app >/dev/null
python3 "$porting" . --brief watering >/dev/null
mkdir -p port/inventory port/drafts
cat > port/inventory/watering.json <<'JSON'
{
  "entries": [
    {
      "kind": "rule", "feature": "watering",
      "what": "A plant can be marked as watered, and the list then says \"Watered today\" next to it for that day; a plant already watered today can be marked again, and nothing changes",
      "evidence": [
        "lib/plant_list_page.dart:13-14",
        "lib/plant_list_page.dart:41-46",
        "lib/plant_list_page.dart:56-61"
      ]
    }
  ],
  "ignored": [
    { "path": "pubspec.yaml", "reason": "build configuration" },
    { "path": "lib/main.dart", "reason": "how the app starts: no behaviour" }
  ]
}
JSON
python3 "$porting" . --join >/dev/null
python3 "$porting" . --decide keep watering >/dev/null
python3 "$porting" . --order watering >/dev/null
cat > port/drafts/watering.md <<'MD'
# Draft: Watering

## Rules
- A plant can be marked as watered.
- The list says "Watered today" next to a plant marked as watered on that day.

## Screens
### Plant list
- Content: `plants.watered` next to a plant that was watered today.
- Actions: `plants.water` takes the name of the plant that was watered.

## Scenarios
### Mark a plant as watered
- Given: the plant "Basil"
- When: I enter "Basil" in `plants.water` and confirm, then open the plant list
- Then: `plants.watered` next to "Basil" says "Watered today"

## Look
No references: the only platform is a command line, and takes no look from the old app.

## Open questions
- A plant already watered today is marked again: the old app changes nothing, while a note in its code says that it should ask first. Which one holds?

## Entries
- Mark a plant as watered: P-001
MD
git add -A
git commit -q -m "chore: draft of watering"
