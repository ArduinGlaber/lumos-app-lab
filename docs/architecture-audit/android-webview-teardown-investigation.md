# Android WebView teardown investigation

## Evidence
- Workflow run: 51395763019 (PR #12, commit 4ccf30ad5e5f73ec6fe3e758b64c1b3dc73d3cc5).
- APK assembly and upload succeeded; failure occurred in connected Android instrumentation.
- Instrumentation XML: 7 tests, 3 failures.
- The Save/Delete test hierarchy showed the Android system dialog "Pixel Launcher isn't responding".
- Camera and document-picker tests failed to locate their exact accessible controls.
- Per-test logcat repeatedly recorded Chromium WebView renderer process crashes between ActivityScenario launches.
- The runtime also logged "WebView.destroy() called while WebView is still attached to window."
- Kernel logs included Binder allocation failures; these are supporting evidence of emulator pressure, not independently proven root cause.

## Change under test
Detach the WebView from its parent ViewGroup before calling WebView.destroy() in MainActivity.onDestroy(). Keep the existing native UIAutomator tap assertions and scroll-into-viewport preconditions unchanged.

## Hypothesis
Destroying an attached WebView may contribute to renderer teardown instability across repeated ActivityScenario launches. This is a focused lifecycle correction, not yet a confirmed root-cause fix.

## Acceptance
- Android APK still builds.
- The attached-WebView runtime warning disappears.
- All 7 instrumentation tests pass in the same CI environment.
- If failures persist, inspect fresh XML/logcat and continue distinguishing emulator ANR, renderer crashes and accessibility/viewport state.
- Physical-device behavior remains a separate evidence layer.
