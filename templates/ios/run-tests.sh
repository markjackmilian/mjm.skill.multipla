#!/bin/bash
# Runs the iOS UI tests and leaves the outcomes in build/test-results.json.
set -uo pipefail
cd "$(dirname "$0")" || exit 2
mkdir -p build
rm -rf build/Test.xcresult build/test-results.json build/xcodebuild.log

xcodegen generate --quiet || exit 2

xcodebuild test \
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
