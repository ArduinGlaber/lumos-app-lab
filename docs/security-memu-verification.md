# Android WebView security and MEmu verification

## Verified implementation on the current main baseline

The shared runtime in lab/adapters/android-webview/runtime/loopback_host.py binds only to 127.0.0.1:8765, requires Authorization: Bearer <session-token> for every /api/* request, compares tokens with hmac.compare_digest, and rejects missing or incorrect credentials with HTTP 401. Android MainActivity generates a 256-bit token with SecureRandom for each Activity session. Release tokens are not written to persistent storage or logs. Bundled static web assets are intentionally public so WebView can load its first document; API reads and writes remain authenticated.

## Local regression and repository secret scan

From the repository root:

    python3 -m unittest discover -s lab/adapters/android-webview/tests -v
    python3 lab/adapters/android-webview/security_scan.py

The scanner is heuristic: it scans tracked text files for private-key markers, common provider-token patterns, and high-entropy values assigned to secret-like names. A clean scan is not a full secret-scanning certification or a historical Git scan.

## Latest CI evidence — PASS, MEmu still pending

- Validated code commit: `b6154bc21b2c517dc8fbb62c1ff6bded0906ffec`.
- Android workflow run [#238](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51817582291): completed successfully.
- Learning catalog, loopback authentication tests, heuristic secret scan, Python syntax checks, APK build and KVM preparation: passed.
- Android instrumentation report: 10 tests, 0 failures, 0 errors. This includes real Save/Delete taps, the native `ACTION_OPEN_DOCUMENT` picker, native camera launch, CRUD, and force-stop prepare/verify in separate processes.
- Independent Hello Lumos generic WebView/API build and Android emulator smoke test: passed in the same workflow run.
- Debug APK artifact: [lumos-field-notes-android-reference](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51817582291/artifacts/17860637632), compressed artifact size 21,068,549 bytes. APK SHA-256: `ff44440bd45f451eb90836c76fa7136b43bb3db6320fdefe10b6e39fac903f16`.

## MEmu acceptance — NO VERIFICADO in this engineering session

This environment has no MEmu installation, `adb` executable, attached Android device, or `/dev/kvm`. CI Android emulator success is not a MEmu test. The script below is prepared for the Windows host where MEmu runs. It installs the debug APK, checks the app process and logcat, verifies the listener address from Android `/proc/net/tcp`, proves missing/invalid credentials return 401, writes through the authenticated API, then performs external force-stop -> relaunch -> fresh-token recovery without reinstalling or clearing app data.

### 1. Enable MEmu ADB and connect

Enable ADB in MEmu settings and start the Android instance. In PowerShell:

    adb version
    adb devices -l

If the instance is not listed, connect using the ADB endpoint shown by your MEmu installation. The common local endpoint is often 127.0.0.1:21503, but verify it in your MEmu configuration:

    adb connect 127.0.0.1:21503
    adb devices -l

Use the exact serial reported by adb devices -l.

### 2. Obtain the debug APK

Download artifact `lumos-field-notes-android-reference` from the successful GitHub Actions run #238:
https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51817582291

Artifact: https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51817582291/artifacts/17860637632

Extract the APK to a known path, for example `C:\\Lumos\\lumos-field-notes-reference-debug.apk`. Verify its SHA-256 against `ff44440bd45f451eb90836c76fa7136b43bb3db6320fdefe10b6e39fac903f16`. This is a debug test artifact built from validated Lab commit `b6154bc21b2c517dc8fbb62c1ff6bded0906ffec`, not a release APK.

### 3. Run from the repository root in PowerShell

Replace the serial with the exact value shown by adb devices -l:

    python .\lab\adapters\android-webview\memu_verify.py --serial 127.0.0.1:21503 --apk C:\Lumos\lumos-field-notes-reference-debug.apk

The script emits PASS markers for process launch, HTTP 401 rejection, exact loopback bind, authenticated data creation, fresh token after relaunch, persisted SQLite recovery, and absence of crash signatures in logcat. It exits non-zero on a failed assertion, does not uninstall the app or clear app data, and removes its temporary ADB forward.

## Scope limits

- CI emulator and Redmi 10 validation do not substitute for MEmu.
- A successful MEmu run validates this Android WebView reference path, not every generated app, OEM, or native adapter.
- The debug APK exposes a private debug-only token file to run-as for test harness access; do not distribute it as a production release.
- Generic create/modify and APK-recovery capability validation remains in the separate blocked block.
