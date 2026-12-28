#!/bin/bash
# Runs the Android UI tests on an emulator. JUnit XML results end up in
# app/build/outputs/androidTest-results/, the captures of the visual references in
# build/captures/.
set -uo pipefail
cd "$(dirname "$0")" || exit 2
export ANDROID_HOME="${ANDROID_HOME:-$HOME/Library/Android/sdk}"
ADB="$ANDROID_HOME/platform-tools/adb"
CAPTURED=app/build/outputs/connected_android_test_additional_output
rm -rf app/build/outputs/androidTest-results build/gradle-test.log "$CAPTURED" build/captures
mkdir -p build/captures

# An emulator that is listed in any state is running or still starting.
EMULATOR_PID=""
if ! "$ADB" devices | grep -qE "^emulator-[0-9]+[[:space:]]"; then
  nohup "$ANDROID_HOME/emulator/emulator" -avd "__ANDROID_AVD__" -no-snapshot-save \
    > build/emulator.log 2>&1 &
  EMULATOR_PID=$!
fi

# Prints the first emulator that has finished booting. Only emulators are
# queried and used, never an attached phone.
booted_emulator() {
  local serial
  for serial in $("$ADB" devices | awk '/^emulator-[0-9]+[[:space:]]+device$/ { print $1 }'); do
    if [ "$("$ADB" -s "$serial" shell getprop sys.boot_completed 2>/dev/null | tr -d '\r')" = "1" ]; then
      echo "$serial"
      return
    fi
  done
}

SERIAL=""
for _ in $(seq 1 120); do
  SERIAL="$(booted_emulator)"
  [ -n "$SERIAL" ] && break
  if [ -n "$EMULATOR_PID" ] && ! kill -0 "$EMULATOR_PID" 2>/dev/null; then
    break
  fi
  sleep 2
done
if [ -z "$SERIAL" ]; then
  if [ -n "$EMULATOR_PID" ]; then
    echo "emulator __ANDROID_AVD__ did not boot; see build/emulator.log"
  else
    echo "an emulator was already listed by adb but did not finish booting; check 'adb devices'"
  fi
  exit 2
fi
export ANDROID_SERIAL="$SERIAL"

./gradlew connectedDebugAndroidTest > build/gradle-test.log 2>&1
STATUS=$?

# Gradle copies them from the emulator into a folder named after it.
if [ -d "$CAPTURED" ]; then
  find "$CAPTURED" -name '*.png' -exec cp {} build/captures/ \;
fi

tail -n 40 build/gradle-test.log
exit $STATUS
