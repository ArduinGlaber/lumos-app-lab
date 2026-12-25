#!/usr/bin/env bash
set -euo pipefail

APP_ID="org.lumos.generated"
APP_APK="${RUNNER_TEMP}/apk/lumos-field-notes-reference-debug.apk"
TEST_APK="${RUNNER_TEMP}/android-app/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk"

# Install the target only before creating test data. After preparation, never run
# Gradle install tasks or reinstall the target package before verification.
if ! adb shell pm path "$APP_ID" | grep -q '^package:'; then
  adb install -r "$APP_APK"
fi
adb install -r "$TEST_APK"

INSTRUMENTATION="$(adb shell pm list instrumentation | tr -d '\r' | sed -n 's/^instrumentation:\([^ ]*\).*target=org\.lumos\.generated.*/\1/p' | head -n 1)"
test -n "$INSTRUMENTATION"
adb shell pm path "$APP_ID" | grep -q '^package:'

APP_UID_BEFORE="$(adb shell dumpsys package "$APP_ID" | tr -d '\r' | sed -n 's/.*userId=\([0-9][0-9]*\).*/\1/p' | head -n 1)"
test -n "$APP_UID_BEFORE"

adb shell am instrument -w -r -e class org.lumos.generated.ForceStopPersistencePrepareTest "$INSTRUMENTATION" | tee "$RUNNER_TEMP/force-stop-prepare.txt"
grep -qE 'OK \([0-9]+ tests?\)' "$RUNNER_TEMP/force-stop-prepare.txt"

# Confirm the package and UID are unchanged before stopping its process.
adb shell pm path "$APP_ID" | grep -q '^package:'
test "$(adb shell dumpsys package "$APP_ID" | tr -d '\r' | sed -n 's/.*userId=\([0-9][0-9]*\).*/\1/p' | head -n 1)" = "$APP_UID_BEFORE"

adb shell am force-stop "$APP_ID"
sleep 2
adb shell pm path "$APP_ID" | grep -q '^package:'
adb shell monkey -p "$APP_ID" -c android.intent.category.LAUNCHER 1
sleep 5
adb shell pidof "$APP_ID"
test "$(adb shell dumpsys package "$APP_ID" | tr -d '\r' | sed -n 's/.*userId=\([0-9][0-9]*\).*/\1/p' | head -n 1)" = "$APP_UID_BEFORE"

adb shell am instrument -w -r -e class org.lumos.generated.ForceStopPersistenceVerifyTest "$INSTRUMENTATION" | tee "$RUNNER_TEMP/force-stop-verify.txt"
grep -qE 'OK \([0-9]+ tests?\)' "$RUNNER_TEMP/force-stop-verify.txt"
