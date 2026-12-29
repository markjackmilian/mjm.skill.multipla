#!/bin/bash
# Runs the iOS UI tests and leaves the outcomes in build/test-results.json and the
# captures of the visual references in build/captures/. With scenario IDs, as in
# ./run-tests.sh SC-014 SC-015, it runs only the tests of those scenarios.
set -uo pipefail
cd "$(dirname "$0")" || exit 2

# Each test as <class>/<function>, from the declarations in the test files.
ONLY=()
for ID in "$@"; do
  FOUND="$(find UITests -name '*.swift' -exec awk -v id="$ID" '
    FNR == 1 { class = "" }
    /^(@?[A-Za-z]+(\([^)]*\))? )*(class|extension) [A-Z]/ {
      sub(/^(@?[A-Za-z]+(\([^)]*\))? )*(class|extension) /, ""); sub(/[^A-Za-z0-9_].*/, ""); class = $0; next
    }
    class != "" && id ~ /^SC-[0-9][0-9][0-9]$/ && match($0, "func test_SC" substr(id, 4) "_[A-Za-z0-9_]*") {
      print class "/" substr($0, RSTART + 5, RLENGTH - 5)
    }' {} +)"
  [ -n "$FOUND" ] || { echo "no test for $ID"; exit 2; }
  for TEST in $FOUND; do ONLY+=("-only-testing:__APP_TARGET__UITests/$TEST"); done
done

rm -rf build/Test.xcresult build/test-results.json build/xcodebuild.log build/captures
mkdir -p build/captures

xcodegen generate --quiet || exit 2

# xcodebuild gives a TEST_RUNNER_ variable to the tests without its prefix.
TEST_RUNNER_CAPTURES_DIR="$PWD/build/captures" xcodebuild test \
  -project "__APP_TARGET__.xcodeproj" \
  -scheme "__APP_TARGET__" \
  -destination "platform=iOS Simulator,name=__IOS_SIMULATOR__" \
  -derivedDataPath build/DerivedData \
  -resultBundlePath build/Test.xcresult \
  ${ONLY[@]+"${ONLY[@]}"} \
  > build/xcodebuild.log 2>&1
STATUS=$?

if [ -d build/Test.xcresult ]; then
  xcrun xcresulttool get test-results tests --path build/Test.xcresult > build/test-results.json
fi

tail -n 40 build/xcodebuild.log
exit $STATUS
