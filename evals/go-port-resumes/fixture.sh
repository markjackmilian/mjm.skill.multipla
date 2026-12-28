#!/bin/bash
# The current folder is the new app of a port that stopped right after the inventory.
set -eu
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
plugin="$(cd "$here/../.." && pwd)"
porting="$plugin/scripts/porting.py"

# A run cannot reach the folder of the plugin: the old app goes beside the folder of the run.
mkdir ../old-app
cp -R "$here/../_fixtures/old-loans/." ../old-app/
python3 "$porting" . --source ../old-app >/dev/null
python3 "$porting" . --brief app >/dev/null
mkdir -p port/inventory
cp "$here/inventory.json" port/inventory/app.json
python3 "$porting" . --join >/dev/null
git init -q -b main
