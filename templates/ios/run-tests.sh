#!/bin/bash
# Runs the iOS UI tests and leaves the outcomes in build/test-results.json and the
# captures of the visual references in build/captures/.
set -uo pipefail
cd "$(dirname "$0")" || exit 2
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
  > build/xcodebuild.log 2>&1
STATUS=$?

if [ -d build/Test.xcresult ]; then
  xcrun xcresulttool get test-results tests --path build/Test.xcresult > build/test-results.json
fi

tail -n 40 build/xcodebuild.log
exit $STATUS
