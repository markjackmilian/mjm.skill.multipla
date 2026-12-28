#!/bin/bash
# Puts an old app in the folder old and starts its port in the folder new, ready for a reader:
#   . old-app.sh <name of the old app in _fixtures>
# A case sources this file from its own fixture.sh. The apps are only read: nothing builds them.
set -eu

fixtures="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
plugin="$(cd "$fixtures/../.." && pwd)"

mkdir new
cp -R "$fixtures/$1" old
python3 "$plugin/scripts/porting.py" new --source old >/dev/null
python3 "$plugin/scripts/porting.py" new --brief app >/dev/null
