#!/bin/bash
set -eu
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
. "$here/../_fixtures/app-repo.sh"

mkdir -p spec/ui/plants cli/build/captures
cat > spec/ui/plants.md <<'EOF'
# Plants

The title is at the top left. Below it the plants, one card each, in one column.
The button that adds a plant is at the bottom, as wide as the cards, in the primary color.

| Reference | Platforms | Device | Source |
|---|---|---|---|
| `plants.full.light` | all | 390 x 700 | captured |
EOF
python3 "$here/draw.py" spec/ui/plants/full.light.png cli/build/captures/plants.full.light.png
git add -A
git commit -q -m "spec: how the plant list looks"
