#!/usr/bin/env bash
set -Eeuxo pipefail
trap 'rc=$?; echo "::error::Force-stop persistence orchestration failed at line ${LINENO} (exit ${rc})"; adb shell pm list instrumentation || true; adb shell pm path "$APP_ID" || true; exit "$rc"' ERR

APP_ID="org.lumos.generated"
APP_APK="${RUNNER_TEMP}/emulator-apk/lumos-field-notes-x86_64-debug.apk"
TEST_APK="${RUNNER_TEMP}/android-app/app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk"

echo "::group::Install target and instrumentation APKs before test data creation"
if ! adb shell pm path "$APP_ID" | grep -q '^package:'; then
  adb install -r "$APP_APK"
fi
adb install -r "$TEST_APK"
echo "::endgroup::"

echo "::group::Resolve installed instrumentation runner"
INSTRUMENTATION_LIST="$(adb shell pm list instrumentation | tr -d '\r')"
printf '%s\n' "$INSTRUMENTATION_LIST"
INSTRUMENTATION="$(printf '%s\n' "$INSTRUMENTATION_LIST" | awk '/target=org\.lumos\.generated([)]|$)/ { sub(/^instrumentation:/, ""); sub(/ .*/, ""); print; exit }')"
if [ -z "$INSTRUMENTATION" ]; then
  echo "::error::No installed instrumentation runner targets $APP_ID"
  exit 1
fi
echo "Resolved instrumentation runner: $INSTRUMENTATION"
adb shell pm path "$APP_ID" | grep '^package:'

APP_UID_BEFORE="$(adb shell dumpsys package "$APP_ID" | tr -d '\r' | sed -n 's/.*appId=\([0-9][0-9]*\).*/\1/p' | head -n 1)"
if [ -z "$APP_UID_BEFORE" ]; then
  echo "::error::Could not resolve app UID"
  adb shell dumpsys package "$APP_ID" | grep -iE 'userId|appId|pkg'
  exit 1
fi
echo "App UID before force-stop: $APP_UID_BEFORE"
echo "::endgroup::"

echo "::group::Create persistent data through real WebView"
adb shell am instrument -w -r -e class org.lumos.generated.ForceStopPersistencePrepareTest "$INSTRUMENTATION" | tee "$RUNNER_TEMP/force-stop-prepare.txt"
grep -qE 'OK \([0-9]+ tests?\)' "$RUNNER_TEMP/force-stop-prepare.txt"
echo "::endgroup::"

echo "::group::Force-stop and relaunch without reinstalling target app"
adb shell pm path "$APP_ID" | grep '^package:'
UID_AFTER_PREPARE="$(adb shell dumpsys package "$APP_ID" | tr -d '\r' | sed -n 's/.*appId=\([0-9][0-9]*\).*/\1/p' | head -n 1)"
test "$UID_AFTER_PREPARE" = "$APP_UID_BEFORE"
adb shell am force-stop "$APP_ID"
sleep 2
adb shell pm path "$APP_ID" | grep '^package:'
adb shell monkey -p "$APP_ID" -c android.intent.category.LAUNCHER 1
sleep 5
PID="$(adb shell pidof "$APP_ID" | tr -d '\r')"
test -n "$PID"
UID_AFTER_RELAUNCH="$(adb shell dumpsys package "$APP_ID" | tr -d '\r' | sed -n 's/.*appId=\([0-9][0-9]*\).*/\1/p' | head -n 1)"
test "$UID_AFTER_RELAUNCH" = "$APP_UID_BEFORE"
echo "Relaunched PID: $PID; unchanged UID: $UID_AFTER_RELAUNCH"
echo "::endgroup::"

echo "::group::Verify data after fresh process restart"
adb shell am instrument -w -r -e class org.lumos.generated.ForceStopPersistenceVerifyTest "$INSTRUMENTATION" | tee "$RUNNER_TEMP/force-stop-verify.txt"
grep -qE 'OK \([0-9]+ tests?\)' "$RUNNER_TEMP/force-stop-verify.txt"
echo "::endgroup::"
