#!/bin/bash
# Runs the Android UI tests on an emulator. JUnit XML results end up in
# app/build/outputs/androidTest-results/.
set -uo pipefail
cd "$(dirname "$0")"
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
ADB="$ANDROID_HOME/platform-tools/adb"
mkdir -p build
rm -rf app/build/outputs/androidTest-results

if ! "$ADB" devices | grep -qE "^emulator-[0-9]+[[:space:]]+device$"; then
  nohup "$ANDROID_HOME/emulator/emulator" -avd "__ANDROID_AVD__" -no-snapshot-save \
    > build/emulator.log 2>&1 &
  "$ADB" wait-for-device
  BOOTED=""
  for _ in $(seq 1 120); do
    if [ "$("$ADB" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ]; then
      BOOTED="yes"
      break
    fi
    sleep 2
  done
  if [ -z "$BOOTED" ]; then
    echo "emulator __ANDROID_AVD__ did not boot; see build/emulator.log"
    exit 2
  fi
fi

./gradlew connectedDebugAndroidTest > build/gradle-test.log 2>&1
STATUS=$?

tail -n 40 build/gradle-test.log
exit $STATUS
