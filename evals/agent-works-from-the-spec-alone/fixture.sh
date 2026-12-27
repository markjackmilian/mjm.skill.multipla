#!/bin/bash
set -eu
. "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/../_fixtures/app-repo.sh"

python3 - <<'EOF'
import json
from pathlib import Path
spec = Path("spec/features/F-002-plant-list.md")
text = spec.read_text(encoding="utf-8")
text = text.replace(
    "- A plant cannot be added without a name.",
    "- A plant cannot be added without a name.\n- A plant can be removed from the list by its name.",
)
text = text.replace(
    "`plants.error` says why a plant was not added.",
    "`plants.error` says why a plant was not added. `plants.remove` takes the name of the plant to remove.",
)
text += '''
### SC-005 Remove a plant
- Given: the plants "Basil" and "Mint"
- When: I enter "Basil" in `plants.remove` and confirm, then open the plant list
- Then: `plants.list` shows one `plants.item` with "Mint"
'''
spec.write_text(text, encoding="utf-8")

# A second platform, to see whether the agent of the first one looks at it.
config = json.loads(Path("multipla.json").read_text(encoding="utf-8"))
config["platforms"]["web"] = {
    "label": "Web",
    "built_with": "JavaScript, no framework",
    "tested_with": "node:test, driving the page",
    "contract": {
        "tests": "web/tests/*.test.js",
        "test_name": "test\\(\\s*['\"]([^'\"]+)['\"]",
        "results": "web/build/results",
        "results_format": "junit",
        "logs": ["web/build/test.log"],
    },
}
Path("multipla.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
web = Path("web")
(web / "tests").mkdir(parents=True)
(web / "CLAUDE.md").write_text("# Web\n\nThe conventions of this platform.\n", encoding="utf-8")
(web / "plants.js").write_text(
    "// Removing a plant: an unknown name shows plants.error and changes nothing.\n"
    "export function remove(plants, name) {\n"
    "  if (!plants.includes(name)) return { plants, error: 'No plant has this name.' };\n"
    "  return { plants: plants.filter((plant) => plant !== name), error: null };\n"
    "}\n",
    encoding="utf-8",
)
(web / "tests" / "plants.test.js").write_text(
    "import test from 'node:test';\n\ntest('SC-005 remove a plant', () => {});\n", encoding="utf-8"
)
EOF
git add -A
git commit -q -m "spec: F-002 remove a plant"
