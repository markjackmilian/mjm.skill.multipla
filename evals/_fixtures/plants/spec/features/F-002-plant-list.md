# F-002 Plant list

## Rules
- The list shows every plant by its name.
- A plant cannot be added without a name.

## Screens
### Plant list
- Content: `plants.list`, with one `plants.item` per plant; `plants.empty` when there are no plants.
- Actions: `plants.add` takes the name of a new plant. `plants.error` says why a plant was not added.

## Scenarios
### SC-002 Empty list
- Given: no plants
- When: I open the plant list
- Then: `plants.empty` is visible

### SC-003 Add a plant
- Given: no plants
- When: I enter "Basil" in `plants.add` and confirm, then open the plant list
- Then: `plants.list` shows one `plants.item` with "Basil"

### SC-004 An empty name is refused
- Given: no plants
- When: I enter "" in `plants.add` and confirm, then open the plant list
- Then: `plants.error` was shown, and `plants.empty` is visible
