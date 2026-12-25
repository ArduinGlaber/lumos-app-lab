# Android WebView security and validation — Block 2 closure

## Validated implementation

The shared runtime in `lab/adapters/android-webview/runtime/loopback_host.py` binds only to `127.0.0.1:8765`, requires `Authorization: Bearer <session-token>` for every `/api/*` request, compares tokens with `hmac.compare_digest`, and rejects missing or incorrect credentials with HTTP 401. Android generates a 256-bit per-Activity token using `SecureRandom`. Release builds do not persist the token or write it to logs. Bundled static assets remain accessible to the trusted local WebView; API reads and writes require authentication.

The repository secret scanner is heuristic. It checks tracked text files for common private-key/provider-token patterns and high-entropy values assigned to secret-like names. A clean result is not a complete secret-scanning certification and does not scan the full Git history.

## Final CI evidence

- Android workflow [#51834463118](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118): success; all three jobs completed successfully.
- Contract/generator regression [#51834463124](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463124): success; all three jobs completed successfully.
- Validated commit: `ccd4b8b308b600a79580c3c5a26161e1ad569c5e`.
- Field Notes Android instrumentation: 10 tests, 0 failures, 0 errors.
- Independent Hello Lumos generic WebView/API build and emulator checks: passed.
- Host-side persistence: prepare 1/1, external force-stop and relaunch without reinstall, verify 1/1; app UID before force-stop: `10211`.
- Instrumentation report: [artifact 17868285480](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17868285480).
- Independent Hello Lumos instrumentation: [artifact 17868405723](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17868405723).

## Physical-device acceptance and lightweight artifact

The user installed the ARM64 APK on the Xiaomi Redmi 10 and confirmed: “Instalé y todo perfecto”.

- APK: `lumos-field-notes-arm64-v8a-debug.apk`
- ABI: `arm64-v8a`
- APK size: 24,138,700 bytes (about 23.0 MiB)
- APK SHA-256: `5cae5ebe1aaf057b49db040f14acd389d02e1454825b5a994940cf9c2351340d`
- GitHub artifact: [lumos-android-arm64-light, artifact 17867637025](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17867637025), compressed artifact size 13,936,980 bytes.

The x86_64 APK is used for emulator tests and is not included in the user-facing ARM64 artifact. Keep the smallest viable artifact without compromising installability, integrity, functionality or checksum verification.

## MEmu status — not executed

MEmu was not available in the engineering session; no MEmu run is claimed. Android CI emulator and physical Redmi 10 validation passed. The MEmu host script remains at `lab/adapters/android-webview/memu_verify.py` for a future Windows/MEmu environment. Treat MEmu as an additional environment-specific check, not as a result already achieved.

## Scope and integration boundary

This is a validated debug/reference adapter, not a production security certification. The debug build exposes a private debug-only token file to the CI harness through `run-as`; do not distribute it as a production release. A successful reference-app run does not prove every arbitrary generated app or OEM/native adapter.

PR #71 remains open and unmerged. This documentation closes the Block 2 validation record only; it does not authorize a merge or release. No changes to `main` were made as part of this closure.

See [Block 2 closure](block-2-closure.md) and [continuous learning log](learning-log.md).
