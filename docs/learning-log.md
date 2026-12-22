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
- **Closure status:** In progress until the shared helper commit and its Android regression run pass.
