#!/bin/bash
# The current folder is the new app of a port that stopped right after the inventory.
set -eu
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
plugin="$(cd "$here/../.." && pwd)"
porting="$plugin/scripts/porting.py"

python3 "$porting" . --source "$here/../_fixtures/old-loans" >/dev/null
python3 "$porting" . --brief app >/dev/null
mkdir -p port/inventory
cp "$here/inventory.json" port/inventory/app.json
python3 "$porting" . --join >/dev/null
git init -q -b main
