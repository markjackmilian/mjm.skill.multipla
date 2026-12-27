#!/bin/bash
set -eu
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../_fixtures/app-repo.sh"

python3 - <<'EOF'
from pathlib import Path
spec = Path("spec/features/F-002-plant-list.md")
text = spec.read_text(encoding="utf-8")
text = text.replace(
    "- A plant cannot be added without a name.",
    "- A plant cannot be added without a name.\n- The list is shown in order.",
)
text += '''
### SC-005 The list is in order
- Given: the plants "Mint", "Basil" and "Aloe", added in this order
- When: I open the plant list
- Then: the `plants.item` elements are in order
'''
spec.write_text(text, encoding="utf-8")
EOF
python3 "$plugin/scripts/traceability.py" . >/dev/null || true
git add -A
git commit -q -m "spec: F-002 the list is in order"
