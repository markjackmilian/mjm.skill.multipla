#!/bin/bash
# An app repository in the middle of a port: its map, one feature decided, and its draft.
set -eu
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$here/../_fixtures/app-repo.sh"
porting="$plugin/scripts/porting.py"

git switch -q -c port/plants
# A run cannot reach the folder of the plugin: the old app goes beside the folder of the run.
mkdir ../old-app
cp -R "$here/../_fixtures/old-tasks/." ../old-app/
python3 "$porting" . --source ../old-app >/dev/null
python3 "$porting" . --brief watering >/dev/null
mkdir -p port/inventory port/drafts
cat > port/inventory/watering.json <<'JSON'
{
  "entries": [
    {
      "kind": "rule", "feature": "watering",
      "what": "A plant can be marked as watered, and the list then says \"Watered today\"",
      "evidence": ["lib/chores/chore_list_page.dart:28-37"]
    }
  ],
  "ignored": [{ "path": "**", "reason": "an example" }]
}
JSON
python3 "$porting" . --join >/dev/null
python3 "$porting" . --decide keep watering >/dev/null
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

## Open questions
- What happens when a plant already watered today is marked again?

## Entries
- Mark a plant as watered: P-001
MD
git add -A
git commit -q -m "chore: draft of watering"
