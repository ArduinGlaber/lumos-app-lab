# Continuous learning log

This log records defects and discoveries from application creation, modification, recovery, and validation. Each entry identifies the responsible layer and the evidence-backed reusable improvement.

## CL-001 — Ambiguous Android UI Automator selector

- **Date:** 2026-12-22
- **Affected validation:** Android instrumentation, PR #5 (test/android-lifecycle-touch).
- **Observed failure:** The Save action was not performed; the test timed out waiting for the note to appear. An earlier selector matched text containing “Save” without requiring an actionable control.
- **Root cause:** The UI Automator locator was based on ambiguous visible text. A static heading such as “Saved notes” could satisfy the text query, so the test did not reliably identify the Save button.
- **Responsible layer:** Android instrumentation test harness / locator strategy. The generated application template was not shown to be defective.
- **Correction:** Require the Android accessibility class android.widget.Button and an exact accessible name. Apply the same rule to Delete. Centralize the strategy in AndroidAccessibilityTestSupport and reject zero or multiple matches.
- **Regression:** saveAndDeleteButtonsRespondToRealDeviceTaps runs on the Android emulator, uses the shared helper, and performs actual UI Automator taps. The full instrumentation suite must pass before this incident is closed.
- **Evidence:** Run 51036367748 passed all three instrumentation tests after the selector was constrained to android.widget.Button; this validates the original correction. A subsequent run must validate the shared helper itself.
- **General lesson:** UI tests must target actionable controls by semantic accessibility role/class and exact accessible name, not by text-only or positional guesses. A passing test is evidence of the exercised interaction, not a full accessibility audit.
- **Closure status:** Closed. Shared helper commit `52c6fd1` was exercised by Android run [51037762601](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51037762601), which passed all three instrumentation tests.

## CL-002 — Native file chooser requires a real user gesture

- **Date:** 2026-12-22
- **Affected validation:** Android WebView instrumentation, PR #7.
- **Observed failure:** The test called `HTMLInputElement.click()` through `evaluateJavascript` and expected Android's document picker to open. The picker activity never appeared.
- **Root cause:** A programmatic DOM click is not equivalent to a real user activation for a privileged file chooser flow. The test did not exercise the interaction contract required by Android/WebView.
- **Responsible layer:** Android UI instrumentation strategy and generated form affordance. The authenticated photo API, storage, and persistence tests passed.
- **Correction:** The generated UI now exposes an explicit, accessibly named `Choose photos` button. Its direct click handler opens the hidden file input. UI Automator taps that button through the Android accessibility tree before asserting that DocumentsUI is foregrounded.
- **Regression:** `webViewPhotoInputOpensNativeAndroidDocumentPicker` uses the shared semantic button selector and a real UiDevice tap. The photo API E2E separately verifies upload, retrieval, persistence across Activity recreation, individual deletion, and cascade cleanup.
- **Evidence:** Initial run 51039529069 passed 4/5 instrumentation tests; the photo API/persistence test passed. The picker test failed because no DocumentsUI activity was launched after a JavaScript-only click. The corrected real-tap test requires a new emulator run before closure.
- **General lesson:** Tests of system-owned UI (document pickers, permission prompts, share sheets, camera flows) must preserve real user activation and interact through Android UI automation. DOM events alone cannot prove native integration.
- **Closure status:** In progress pending a passing emulator run of the corrected user-gesture regression.
