# Continuous learning log

This log records defects and discoveries from application creation, modification, recovery, and validation. Each entry identifies the responsible layer and the evidence-backed reusable improvement.

## CL-001 — Ambiguous Android UI Automator selector

- **Date:** 2026-12-22
- **Affected validation:** Android instrumentation, PR #5 (test/android-lifecycle-touch).
- **Observed failure:** The Save action was not performed; the test timed out waiting for the note to appear. An earlier selector matched text containing “Save” without requiring an actionable control.
- **Root cause:** The UI Automator locator was based on ambiguous visible text. A static heading such as “Saved notes” could satisfy the text query, so the test did not reliably identify the Save button.
- **Responsible layer:** Android instrumentation test harness / locator strategy. The generated application template was not shown to be defective.
- **Correction:** Require the Android accessibility class android.widget.Button and an exact accessible name. Apply the same rule to Delete. Centralize the strategy in AndroidAccessibilityTestSupport and reject zero or multiple matches.

- **Follow-up review:** The original teardown order stopped Python before stopping WebView loading. The new order destroys the detached WebView first, then stops the server; CI validation is pending.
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
- **Evidence:** Initial run 51039529069 passed 4/5 instrumentation tests; the photo API/persistence test passed. The picker test failed because no DocumentsUI activity was launched after a JavaScript-only click. Corrected runs 51040414712, 51040447848 and 51040469617 passed.
- **General lesson:** Tests of system-owned UI (document pickers, permission prompts, share sheets, camera flows) must preserve real user activation and interact through Android UI automation. DOM events alone cannot prove native integration.
- **Closure status:** Closed. Corrected Android runs 51040414712, 51040447848 and 51040469617 passed.


## Historical review — GitHub Actions audit (2026-12-21 to 2026-12-22)

Audit scope: 49 workflow runs in the repository (18 contract/generator runs and 31 Android runs, using the latest attempt shown by GitHub). All 18 contract runs completed successfully. Of the 31 Android runs, 13 completed successfully and 18 ended in failure; run 50942692212 succeeded on attempt 2 after a dependency-registry throttling failure on attempt 1. A failed Android run sometimes still produced an APK and checksum; build and validation outcomes must be reported independently.

## CL-003 — Complete Gradle project and plugin repository bootstrap

- **Responsible layer:** Android build configuration / dependency resolution.
- **Observed:** Runs 50927852088, 50928162439 and 50928167622 failed before app compilation: the copied directory initially lacked a Gradle build root, then Android/Chaquopy plugins could not be resolved.
- **Root cause:** A valid app module is insufficient without root Gradle settings/build files and plugin-resolution repositories.
- **Reusable rule:** Check the root project layout and `pluginManagement.repositories` (Google, Maven Central and Gradle Plugin Portal as required) before changing application code.
- **Regression/evidence:** Later APK assembly succeeded, including runs 50932258119, 50941459979 and 50942692212.

## CL-004 — Use an explicit Gradle project directory in nested action scripts

- **Responsible layer:** CI shell/process working-directory boundary.
- **Observed:** Run 50940871380 reached instrumentation setup but Gradle reported that the current directory did not contain a Gradle build.
- **Root cause:** A directory change made in one shell context was not in effect in the later emulator action script.
- **Correction:** Pass `--project-dir "$RUNNER_TEMP/android-app"` to Gradle.
- **Regression/evidence:** Run 50941459979 passed the full Android workflow after the correction.

## CL-005 — Keep Python smoke tests in standalone files

- **Responsible layer:** CI shell/YAML script composition.
- **Observed:** Run 50928173991 emitted `/usr/bin/sh: import: not found`.
- **Root cause:** A Python heredoc was split by the action script boundary and interpreted as shell commands.
- **Correction:** Extract the smoke test to `lab/adapters/android-webview/smoke_test.py` and invoke it with `python3`.
- **Regression/evidence:** PR #1 and run 50932258119 passed.

## CL-006 — Initialize static web root before route-specific handling

- **Responsible layer:** Python HTTP server.
- **Observed:** Run 50939955451 failed `test_static_frontend_remains_available_without_token` with `UnboundLocalError: web_root`.
- **Root cause:** The request handler referenced `web_root` before that local variable had been initialized on the static GET path.
- **Correction and regression:** Initialize the web root before dispatching routes and retain a test proving static frontend access works without API credentials. The later authenticated API and WebView runs passed.

## CL-007 — Make Android server shutdown session-owned and idempotent

- **Responsible layer:** Android Activity lifecycle / Python server lifecycle.
- **Observed risk:** Destroying or recreating an Activity could leave a Python server alive or allow a stale Activity to affect a newer session.
- **Correction:** Bind shutdown to the expected session token, revoke the token before shutdown, wait for the server thread, and make repeated shutdown safe.
- **Regression/evidence:** PR #4 lifecycle test and Android run 50942692212 passed, including session rotation and idempotent shutdown.

## CL-008 — Scope loopback API authentication to one Activity session

- **Responsible layer:** Android-WebView security boundary.
- **Reusable rule:** Generate a cryptographically random per-session token; require Bearer auth on every `/api/*` route; compare tokens in constant time; keep tokens out of URLs, logs and persistent release storage; test missing, wrong, rotated and valid credentials.
- **Evidence:** PR #2 runs 50940102005 and 50940195005, plus lifecycle run 50942692212.

## CL-009 — Report the actual test layer, not a broader claim

- **Responsible layer:** Test strategy / evidence reporting.
- **Discovery:** The initial smoke test exercised HTTP and SQLite. PR #3 added a real WebView/JavaScript/API/SQLite E2E flow. PR #5 added UIAutomator taps through Android's accessibility tree.
- **Reusable rule:** DOM `.click()` proves DOM behavior only. It does not prove Android input dispatch, native system UI or a complete accessibility audit.
- **Evidence:** Runs 50941459979, 51037725437 and 51037762601.

## CL-010 — Treat Maven HTTP 429 as dependency infrastructure throttling

- **Responsible layer:** External dependency registry / CI reliability.
- **Observed:** PR #4 run 50942692212 attempt 1 was blocked by Maven Central HTTP 429 while resolving JUnit dependencies.
- **Correction:** Retry only the failed Android job rather than rerunning successful jobs or changing app code.
- **Evidence:** Attempt 2 of the same run passed. A retry is not itself proof of a code fix; preserve the original cause and both attempts.

## CL-011 — Preserve artifacts when later validation fails

- **Responsible layer:** CI artifact/evidence pipeline.
- **Discovery:** Several Android jobs uploaded APKs and checksums before emulator/instrumentation failed, e.g. runs 50928173991 and 51039529069.
- **Reusable rule:** Upload build artifacts and test reports with `if: always()` after their production point. Report compilation, artifact availability and device-test outcome separately.
- **Evidence:** Failed runs 51040386402 and 51040364631 also retained APK and instrumentation-report artifacts.

## CL-012 — Record successful runs as bounded capability evidence

- **Responsible layer:** Verification and release documentation.
- **Reusable rule:** A green run proves only the checks it actually executed. Record commit, workflow, test layer, artifact hash and limitations; emulator success is not MEmu, physical-device or production validation.
- **Evidence:** Contract run 50927851962; WebView E2E run 50941459979; lifecycle run 50942692212; UIAutomator run 51037762601.

## CL-013 — Diagnose instrumentation failures from test reports

- **Responsible layer:** Android instrumentation / CI observability.
- **Observed:** Multiple PR #5 and PR #7 runs compiled and uploaded the APK but failed at `connectedDebugAndroidTest`; Gradle's final message only said that tests failed.
- **Reusable rule:** Inspect XML/HTML test reports and identify the failing test/assertion before changing code. Ignore unrelated emulator boot/kernel warnings unless they correlate with a failed assertion or step.
- **Evidence:** Runs 51021859654–51033956684 and report artifacts named `lumos-android-instrumentation-reports`.

## Audit conclusion

The initial CI runs did not automatically create or load lessons. This audit now seeds the catalog with reusable rules and evidence. New failures must be triaged into a root cause, layer, reusable rule and regression; a raw red/green status is not a lesson. The machine-readable catalog is `lab/knowledge/lessons.json`; this file remains the human-readable history.


## CL-014 — Make nested unittest discovery imports explicit

- **Date:** 2026-12-22
- **Affected validation:** PR #8, learning-catalog tests in both workflows.
- **Observed failure:** Runs 51042278143 and 51042277567 loaded the test file but failed with `ModuleNotFoundError: No module named 'load_lessons'`.
- **Root cause:** `unittest discover -s lab/knowledge/tests` adds the discovery start directory to the import path; it does not automatically add the parent directory containing `load_lessons.py`.
- **Responsible layer:** Python test harness / import-path configuration.
- **Correction:** Explicitly add the knowledge module directory to `sys.path` in the test module before importing the loader.
- **Regression:** Both workflows run the same `python -m unittest discover -s lab/knowledge/tests -v` command.
- **General lesson:** Test discovery commands and Python import roots are separate concerns. A test must not rely on an assumed working-directory or parent-path side effect.
- **Closure status:** Pending rerun of both CI workflows after the import-path correction.

 
## CL-015 — Do not overconstrain WebView accessibility selectors to a native class

- **Date:** 2026-12-22
- **Affected validation:** Android WebView instrumentation, PR #8 / run 51042462171.
- **Observed failure:** Four of five instrumentation tests passed. The native document-picker test failed before tapping because the helper could not find `Choose photos` using the combined selector `android.widget.Button` + exact text.
- **Evidence from the generated UI:** The frontend declares a real HTML `button` with visible text and `aria-label="Choose photos"`; the photo API, persistence, Activity recreation and other interaction tests passed. The failing assertion therefore points first to the test locator's accessibility mapping, not to the photo storage path.
- **Root-cause hypothesis:** The shared helper assumes WebView exposes this control specifically as `android.widget.Button` with its accessible name in the text field. WebView may expose the name as a content description or use a different native class mapping. This is an overconstraint in the Android test harness; the next emulator run must confirm the corrected locator.
- **Responsible layer:** Android instrumentation / accessibility locator strategy.
- **Correction:** Search for the exact accessible name as either clickable text or clickable content description, without assuming a native class. Continue to reject zero or multiple matches and perform a real `UiDevice` tap.
- **Regression:** `webViewPhotoInputOpensNativeAndroidDocumentPicker` must find exactly one actionable `Choose photos` control, tap it, and verify that DocumentsUI opens. Keep the photo API/persistence test independent.
- **Closure status:** Pending emulator rerun. Do not close this lesson until the native picker test passes.

## CL-016 — Distinguish emulator system UI stalls from WebView accessibility failures

- **Affected areas:** Android, workflow, test harness, emulator, accessibility.
- **Rule:** When UiAutomator cannot find an expected WebView control, inspect the full accessibility hierarchy and foreground package before changing HTML or selectors. If the hierarchy shows a system ANR dialog, a frozen process, Binder allocation failures, or another system surface instead of the app, classify it as emulator/runtime instability first. Preserve native-tap assertions; improve emulator resources or stability and rerun before changing application accessibility semantics.
- **Evidence:** PR #9 run 51137723561 showed the Android system dialog “Pixel Launcher isn't responding” in the accessibility hierarchy, with Binder transaction failures and DeadObjectException. Runs 51148836545 and 51149865432 showed that scrolling controls into the viewport was a separate issue and made the native camera and document-picker taps pass. PR #9 run 51154409638 attempt 2 and PR #14 run 51400610211 again showed the launcher ANR replacing the app surface.
- **Regression:** On Android instrumentation failure, inspect XML/HTML hierarchy and per-test logcat. Distinguish ANR/system surfaces from WebView viewport visibility; scroll each target control into view before its native UiDevice tap. Emulator workflow uses 4 cores, 4096M RAM and 1024M heap.
- **Status:** Active.

## CL-017 — Isolate instrumentation tests that share persistent app data

- **Affected areas:** Android, test harness, database, storage, workflow.
- **Rule:** Android instrumentation tests that launch the same installed application share its persistent SQLite database and private files across ActivityScenario instances. Use unique fixture identifiers, scope assertions to the fixture under test, and delete created records/files during teardown or at the end of each test. Never assume a fresh database between test methods unless the harness explicitly clears app data.
- **Evidence:** PR #9 run 51152267541: the native camera shutter and review confirmation returned a captured JPEG to the WebView, and the camera test saved it through the authenticated API; the following photo attachment test failed because it counted the camera test's still-persisted photo as its own.
- **Regression:** The camera capture test deletes its own note after verifying the stored JPEG is readable; photo attachment tests assert against their own note IDs and the full connectedDebugAndroidTest suite passes without cross-test residue.
- **Status:** Active.

## CL-018 — Scroll WebView actions into the viewport before native UI taps

- **Affected areas:** Android, UI, test harness, accessibility, WebView.
- **Rule:** A WebView control may exist in the DOM and expose the correct accessible name yet remain absent from UiAutomator's current accessibility tree when it is outside the visible viewport. Before a native tap, scroll the specific action into view and wait until its bounding rectangle intersects the viewport; then locate it by exact accessible name and perform the real UiDevice tap. Do not replace the native tap with JavaScript click().
- **Evidence:** Run 51148836545: after the camera button was scrolled into view, `takePhotoLaunchesTheNativeSystemCamera` passed; the next test failed on Choose photos, which had not yet been scrolled. Run 51149865432: after applying the same viewport precondition to Choose photos, all 7 Android instrumentation tests passed.
- **Regression:** Both `takePhotoLaunchesTheNativeSystemCamera` and `webViewPhotoInputOpensNativeAndroidDocumentPicker` scroll their own button into view, verify viewport intersection, tap through UiDevice, and assert that the corresponding native Android activity opens.
- **Status:** Active.

## CL-019 — Keep the Lab product UI separate from generated application interfaces

- **Date:** 2026-12-23
- **Affected area:** Product UI architecture and regression strategy.
- **Discovery:** The repository contained the generated-notes frontend and the Android WebView app shell, but no interface for Lumos App Lab itself. Reusing either existing frontend would couple two products with different users, data and lifecycles.
- **Root cause:** The initial repository architecture described the generation engine and platform adapters but did not yet define a first-party workspace UI boundary.
- **Responsible layer:** Product architecture / UI separation.
- **Correction:** Add the Lab workspace independently under `lab/ui/`, with its own static server and explicit integration boundary. Leave generator templates and the Android app shell unchanged.
- **Regression:** `LabUITests.test_ui_assets_keep_the_three_approved_sections` verifies the Chat, Projects and Activity contract; `LabUITests.test_local_server_serves_ui_health_and_explicit_api_boundary` verifies the local server and that unimplemented APIs do not pretend to return project data.
- **Evidence:** Initial implementation on branch `feat/lumos-lab-mobile-ui`; CI result pending.
- **General lesson:** A product's own workspace UI must remain separate from the UI generated for applications built by that product.
- **Closure status:** Active until the new regression tests pass in GitHub Actions.


## CL-020 — Detach WebView before destroying the Activity view

- **Date:** 2026-12-23
- **Affected validation:** Android WebView lifecycle instrumentation, PR #12 failure and PR #14 correction.
- **Observed failure:** Run 51395763019 built the APK but failed three of seven instrumentation tests. The per-test logs repeatedly emitted `WebView.destroy() called while WebView is still attached to window`.
- **Root cause:** The Activity teardown path destroyed the WebView while it remained attached to its parent. This is a concrete lifecycle defect; it is not established as the sole cause of every intermittent instrumentation failure.
- **Responsible layer:** Android Activity lifecycle / WebView resource teardown.
- **Correction:** Stop WebView loading, remove it from its parent `ViewGroup`, call `WebView.destroy()`, and only then stop the embedded loopback Python server. This prevents active page requests racing server shutdown.
- **Regression:** Full `connectedDebugAndroidTest` suite, including Activity recreation, real Save/Delete taps, photo picker and camera flows. Inspect XML and per-test logcat, not only Gradle's final status.
- **Evidence:** PR #13 run 51397752729 with the old teardown code passed 6/7; the camera test failed to find its accessible control and attached-WebView warnings remained. Another old-code run, 51397961424, passed 7/7 but still emitted nine attached-WebView warnings, proving that the selector failure is intermittent and that green status alone does not clear the teardown defect. PR #14 run 51397467449, after detaching before destroy, passed all seven tests (XML: 0 failures, 0 errors); its reports contained no attached-WebView warning or Pixel Launcher ANR. Chromium renderer termination messages remained but did not fail tests.
- **General lesson:** Android views with their own rendering process must be detached from the view hierarchy before destruction. Preserve native interaction assertions and classify remaining emulator/runtime messages separately from test outcomes.
- **Closure status:** The teardown warning correction is validated in the CI emulator. It does not prove the sole cause of the intermittent camera selector failure. Physical-device validation remains a separate acceptance layer.


## CL-021 — Capture the native accessibility hierarchy and foreground package

- **Date:** 2026-12-23
- **Affected validation:** Android WebView instrumentation, especially `takePhotoLaunchesTheNativeSystemCamera`.
- **Observed:** Run 51397752729 failed the `Take photo` lookup (6/7); run 51397961424 passed 7/7 with the old teardown code; run 51397467449 passed 7/7 after the detach correction; run 51398756154 again failed the camera lookup (6/7) without an ANR.
- **New diagnostic evidence:** Run 51400610211 failed 3/7. The failure-time hierarchy for Save note, Choose photos and Take photo showed `com.android.systemui` and the system dialog `Pixel Launcher isn't responding`. The app controls were absent because the emulator was showing a system ANR surface. This confirms the emulator-stall class already described by CL-016.
- **Evidence boundary:** The 51398756154 camera lookup failure had no Pixel Launcher ANR. Run 51401846032 also had no ANR for the photo controls: the foreground package was org.lumos.generated and the WebView/Saved notes tree was present, but Choose photos and Take photo were absent from the native tree. This is a separate WebView accessibility synchronization case from the system ANR overlay.
- **Responsible layer:** Android emulator / system UI / WebView accessibility synchronization; exact cause of non-ANR selector failures remains under investigation.
- **Diagnostic correction:** The shared UIAutomator helper logs the foreground package and native accessibility hierarchy. The camera and picker tests now also capture DOM visibility, computed style, focus and viewport geometry on failure; they focus the DOM control and wait for native UI idle before attempting the real tap. The duplicate Save-button dump was removed so all controls use the same diagnostic.
- **Regression:** Repeat all seven instrumentation tests; for every missing control, preserve the foreground package and hierarchy, then classify ANR/system surface, renderer, viewport and selector state separately.
- **Closure status:** Active. The attached-WebView teardown warning is addressed separately by CL-020; the emulator ANR and non-ANR selector instability are not yet considered fixed.

## CL-022 — Compile Android instrumentation against Android platform APIs

- **Date:** 2026-12-23
- **Affected validation:** PR #14 diagnostic accessibility-hierarchy capture, Android instrumentation compilation.
- **Observed failure:** Run 51400019214 failed before emulator startup at `compileDebugAndroidTestJavaWithJavac`: the Android platform stubs did not expose `java.nio.file.Files.readString(Path, Charset)`, even though CI used JDK 17.
- **Root cause:** The test helper was written against Java SE/JDK API availability rather than the API surface provided by the Android compile SDK.
- **Responsible layer:** Android instrumentation source / platform API compatibility.
- **Correction:** Replace `Files.readString` with `FileInputStream`, `ByteArrayOutputStream` and `StandardCharsets.UTF_8`.
- **Regression:** The Android workflow must compile the instrumentation source set before connected tests. Preserve the failure-time accessibility hierarchy capture.
- **General lesson:** JDK 17 being available to Gradle does not make every Java SE API available in `android.jar`. Check the Android platform API surface for all app and instrumentation sources.
- **Closure status:** Pending Android CI rerun after the compatibility correction.


## 2026-12-23 — WebView renderer restart leaves an incomplete native accessibility tree

- **Síntoma:** In Android run 51406353279, the native UIAutomator lookup for Take photo failed although JavaScript reported the button as visible, focused and inside the viewport.
- **Evidencia:** The test XML reported 6/7 passing. The foreground package remained org.lumos.generated; the DOM snapshot showed display:inline-block, visibility:visible, opacity:1, focused:true and a non-zero viewport rectangle. The native hierarchy contained the WebView and Saved notes subtree, but the entire upper form subtree was absent.
- **Causa probable / evidencia de entorno:** Per-test logcat recorded Chromium renderer process 4674 crashing immediately before a replacement sandboxed WebView process launched. No Pixel Launcher ANR dialog was present. This is consistent with a renderer restart and stale/incomplete accessibility snapshot; it is not evidence that the HTML selector is wrong.
- **Capa responsable:** Android emulator / Chromium WebView renderer / UIAutomator accessibility synchronization. The app's native camera bridge was not reached by this failed test.
- **Acción:** Preserve the renderer-crash evidence in CL-021. Do not weaken the native-tap assertion or change HTML labels based on this failure. Compare the next complete run and only then decide whether the Activity needs explicit onRenderProcessGone recovery or the test harness needs a bounded accessibility refresh.
- **Estado:** Diagnóstico mejorado; no aplicación fix claimed. Latest independent Hello Lumos Android job remains green.
- **Prueba de regresión:** Re-run the complete seven-test Field Notes instrumentation suite and require the camera control to reappear in the native tree after any renderer restart.


## 2026-12-23 — Wait for Activity token delivery before generic WebView API probes

- **Síntoma:** In run 51407204106, the independent Hello Lumos emulator HTTP probe passed, but GenericWebViewSmokeTest failed with Authentication token not received.
- **Causa raíz:** The JavaScript API wrapper existed before MainActivity dispatched the per-Activity authentication token. The instrumentation treated wrapper availability as API readiness and raced token injection.
- **Capa responsable:** Test harness / WebView startup synchronization, not the Python host or API route.
- **Corrección:** The frontend now sets window.__lumosAuthReady only after receiving lumos-auth-token; instrumentation waits for that flag before calling authenticated routes.
- **Estado:** Fix added; awaiting the next Android instrumentation run.
- **Prueba de regresión:** The generic WebView instrumentation test must wait for token readiness and then read /api/health; the emulator smoke script continues to assert unauthenticated HTTP 401.



## CL-023 — Bound WebView accessibility refresh after renderer restart

- **Date:** 2026-12-23
- **Affected validation:** Field Notes Android instrumentation, workflow run [51411752724](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51411752724).
- **Observed:** APK assembly succeeded and 6/7 instrumentation tests passed. Only `takePhotoLaunchesTheNativeSystemCamera` failed because UIAutomator could not find the native `Take photo` control.
- **Evidence:** The failure-time DOM snapshot reported the button as visible, focused, non-transparent and inside the viewport. The per-test logcat recorded a Chromium WebView renderer crash immediately after the camera test began, followed by a replacement sandboxed renderer process. The run also logged Binder allocation pressure; this is correlated environment evidence, not proof of a single root cause. No evidence in this report establishes that the HTML button or camera bridge is defective.
- **Responsible layer:** Android emulator / Chromium renderer / WebView native accessibility synchronization.
- **Correction under test:** The Field Notes instrumentation now performs up to four bounded accessibility refresh-and-lookup attempts with short increasing waits. Every successful activation still uses the exact native UIAutomator accessible-name lookup and real tap; no DOM-click fallback or relaxed selector is introduced.
- **Regression:** Require the camera flow to launch the native camera and complete the capture/save assertions. Inspect the next XML and per-test logcat. If the native node remains absent after four attempts, keep the failure visible and investigate Activity-level renderer recovery rather than extending retries indefinitely.
- **Status:** Mitigation committed; CI validation pending. The independent Hello Lumos Android workflow passed in the same PR run, so this Field Notes-specific instrumentation failure does not invalidate the generic starter result.



## CL-024 — Stop the API smoke-test Activity before UI instrumentation

- **Date:** 2026-12-23
- **Affected validation:** Field Notes and generic Hello Lumos Android instrumentation, workflow run [51437293420](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51437293420).
- **Observed:** Field Notes APK assembly and the independent Hello Lumos emulator/API/WebView checks passed. Field Notes instrumentation passed 4/7 tests; the Save, Choose photos and Take photo native UI tests failed. The report captured a Pixel Launcher ANR dialog for the Save failure; the two photo failures had visible/focused DOM controls but no corresponding native accessibility nodes after four refresh attempts.
- **Root-cause hypothesis:** Both workflow jobs explicitly launch MainActivity to expose the debug-only token to the external HTTP smoke probe, then start ActivityScenario instrumentation without stopping that manually launched Activity. The smoke-test WebView/renderer therefore remains alive while instrumentation launches and destroys its own Activities. The repeated renderer terminations and emulator ANR are consistent with avoidable extra WebView/process pressure, although this run alone does not prove it is the only cause.
- **Responsible layer:** CI Android test orchestration / emulator resource lifecycle, not the Field Notes or generic application domain.
- **Correction under test:** After each authenticated HTTP smoke probe, issue `adb shell am force-stop org.lumos.generated` and wait briefly before `connectedDebugAndroidTest`. Apply the same isolation boundary to both Field Notes and Hello Lumos workflows. Keep the bounded native accessibility retry and exact real UIAutomator tap assertions; do not mask failures with DOM clicks.
- **Regression:** Run both Android jobs. Require the generic Hello Lumos instrumentation to pass and the Field Notes suite to reach 7/7. Inspect fresh XML/logcat for launcher ANR and WebView renderer events. If failures remain, classify them separately rather than assuming this hypothesis was confirmed.
- **Status:** CI orchestration correction committed; validation pending.

## CL-025 — Keep automatic adapter selection domain-neutral

- **Date:** 2026-12-23
- **Affected capability:** Conversational project creation and adapter routing.
- **Observed discovery:** The generic Python/WebView starter was declared only for `general-mobile`, and the resolver selected exact-domain adapters ahead of wildcard capability. An unrelated domain could therefore be rejected or routed toward a product-specific generator instead of the generic starter.
- **Responsible layer:** Adapter registry contract, adapter resolver and generic generator.
- **Correction:** The starter now declares explicit wildcard domain support; the generator no longer enforces the sample domain. Automatic stack selection prefers the domain-neutral adapter, while an explicitly selected stack can still prefer an exact-domain adapter. Product-specific Notes generation is not used as a generic chat-creation fallback.
- **Regression:** `test_unknown_domain_uses_the_domain_neutral_starter_not_field_notes`, `test_auto_stack_prefers_generic_starter_over_product_specific_adapter` and `test_generates_for_an_unrelated_application_domain`.
- **Evidence:** Implementation commits `27d24a1`, `6d96abd`, `729d254`, `09a1917`, `00e2f01` and `524208e` on `feat/project-creation-tools`.
- **Status:** Active; CI validation pending.

## CL-026 — Generate projects in isolation without executing generated source

- **Date:** 2026-12-23
- **Affected capability:** Chat-driven project creation, workspace persistence and security.
- **Observed discovery:** Connecting an AI tool to a source generator creates a new trust boundary: model-produced contracts can contain credential-like text, generated files must not overwrite existing work, and generated application code must not be executed merely to validate a scaffold.
- **Responsible layer:** Conversational tool dispatch, project creation engine and local workspace boundary.
- **Correction:** The creation tool accepts only validated create contracts, invokes only the trusted domain-neutral starter, writes to a new workspace outside the Lab repository, rejects existing output, screens contract text for common embedded credentials, performs syntax checks without running generated app code, initializes a local Git repository and records commit/evidence in SQLite. Unsupported adapters are registered as blocked rather than silently redirected.
- **Regression:** `test_creates_and_versions_a_project_for_an_unrelated_domain`, `test_unsupported_native_stack_is_registered_as_blocked_without_source`, `test_existing_output_is_never_overwritten` and `test_embedded_credentials_are_rejected_before_any_files_are_created`.
- **Evidence:** Implementation commits `321c549`, `dcba096`, `3e3d081`, `55c3aad` and `58eaaaa` on `feat/project-creation-tools`.
- **Status:** Active; CI validation pending.


## CL-027 — Orchestrate force-stop persistence outside the instrumentation process

- **Date:** 2026-12-25
- **Affected validation:** Android process-death and persistence E2E, PR #68.
- **Observed failure:** Calling `adb force-stop` from an instrumentation process hosted by the application can terminate the process that is supposed to report the test result.
- **Root cause:** The test runner and target app share the process/package lifecycle boundary being deliberately stopped.
- **Responsible layer:** Android E2E orchestration / test harness.
- **Correction:** Move the sequence to a host-side shell orchestrator: prepare data, force-stop the package externally, relaunch a fresh process, then run verification. Do not reinstall between the phases.
- **Regression:** `ForceStopPersistencePrepareTest`, `run_force_stop_persistence.sh` and `ForceStopPersistenceVerifyTest`.
- **Evidence:** PR #68 runs 51701997347 and 51712049730 exposed the original orchestration failures; merged commit `b00b6ba48c7a5a10e446abc9b028b4bc4458f27b`, run [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894) passed.
- **General lesson:** Test process death from outside the process being killed; then verify durable storage from a newly launched process.
- **Status:** Closed for the tested Android template and CI environment; physical Redmi 10 validation also confirmed by the user.

## CL-028 — Preserve one installation across multi-phase persistence tests

- **Date:** 2026-12-25
- **Affected validation:** Android force-stop persistence, PR #68.
- **Observed failure:** The target package disappeared between prepare and verify phases when separate instrumentation/runner phases could redeploy or reinstall the app.
- **Root cause:** The test workflow allowed an installation-changing Gradle phase between the two halves of a test that was intended to preserve app data.
- **Responsible layer:** CI workflow orchestration / Android test harness.
- **Correction:** Run prepare → force-stop → relaunch → verify sequentially from one host-side script, checking package presence and identity around the sequence.
- **Regression:** `run_force_stop_persistence.sh` checks the installed package and verifies the prepared record after relaunch.
- **Evidence:** Runs 51709349990, 51776942898, 51788632219 and final passing run [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894).
- **General lesson:** A process-death test must not accidentally include an install/deploy operation that invalidates the data-preservation premise.
- **Status:** Closed for the tested workflow.

## CL-029 — Declare Android package visibility for intent-handler queries

- **Date:** 2026-12-25
- **Affected validation:** Native photo document picker, PR #68.
- **Observed failure:** `PackageManager.resolveActivity(ACTION_OPEN_DOCUMENT, image/*)` returned null before the test interacted with the WebView picker control.
- **Root cause:** Android 11+ package-visibility filtering can hide handlers from PackageManager queries when the app manifest does not declare the relevant intent query. The null result did not establish that the system picker was absent.
- **Responsible layer:** Android manifest / test precondition.
- **Correction:** Add a narrow manifest-level `<queries>` intent for `ACTION_OPEN_DOCUMENT`, `CATEGORY_OPENABLE` and MIME type `image/*`; retain the existing camera query.
- **Regression:** `webViewPhotoInputOpensNativeAndroidDocumentPicker` plus the native UI foreground assertion.
- **Evidence:** Run 51797371421 failed at the precondition; commit `2020ca9bc69538b260e83ea0c77a1c005626b933`; run [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894) passed. User confirmed operation on Redmi 10.
- **General lesson:** On Android 11+, distinguish package-visibility filtering from actual absence of a system handler.
- **Status:** Closed for the declared picker intent and tested environments.

## CL-030 — Avoid vendor-specific document-picker package assumptions

- **Date:** 2026-12-25
- **Affected validation:** Native photo picker, PR #68.
- **Observed failure:** A test assumption tied picker success to a particular DocumentsUI package name, although system handlers may vary across emulator images and OEM builds.
- **Root cause:** The test asserted an implementation detail instead of the Android intent/UI contract.
- **Responsible layer:** Android instrumentation assertion.
- **Correction:** Verify the resolved intent handler and actual foreground native picker UI without requiring one vendor-specific package identifier.
- **Regression:** `webViewPhotoInputOpensNativeAndroidDocumentPicker` uses a real UI Automator tap and confirms the native picker appears.
- **Evidence:** PR #68 picker investigation and passing run [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894); physical Redmi 10 confirmation by the user.
- **General lesson:** Test platform contracts and observable behavior, not one OEM's package naming.
- **Status:** Closed for the tested picker flow.

## CL-031 — Include shared instrumentation tests in the generated Android source set

- **Date:** 2026-12-25
- **Affected validation:** Android E2E template compilation, PR #68.
- **Observed failure:** Instrumentation reported `ClassNotFoundException` for test classes that existed in the Lab repository but were absent from the generated app module.
- **Root cause:** The shared test sources were not copied into the generated module's `src/androidTest` source set before Gradle execution.
- **Responsible layer:** Adapter template / workflow staging.
- **Correction:** Explicitly stage the test classes into the generated Android module's instrumentation source set.
- **Regression:** Compile and execute the prepare, verify, lifecycle/touch and WebView E2E classes in the Android workflow.
- **Evidence:** Run 51792825766; final passing run [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894).
- **General lesson:** Repository presence is not build inclusion; validate the actual source set consumed by the build tool.
- **Status:** Closed for the Android WebView template workflow.

## CL-032 — Recover transient emulator launcher ANRs separately from app failures

- **Date:** 2026-12-25
- **Affected validation:** Android real-tap instrumentation, PR #68.
- **Observed failure:** UI Automator encountered the Pixel Launcher "not responding" dialog, preventing the tap test from proceeding.
- **Root cause:** The observed blocker was a transient emulator system-UI stall, not an assertion showing that the generated app's control was unresponsive.
- **Responsible layer:** Emulator/test-harness resilience.
- **Correction:** Detect and handle the explicit system recovery dialog, wait for it to disappear, relaunch the target Activity, then continue the real-tap assertions.
- **Regression:** `ActivityLifecycleAndTouchTest` verifies the recovery and subsequent UI Automator interactions.
- **Evidence:** Run 51794293729 exposed the ANR; runs 51797371421 and [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894) passed.
- **General lesson:** Separate emulator system-UI instability from application defects, but preserve evidence and require the application interaction to pass after recovery.
- **Status:** Closed for the tested emulator workflow.

## CL-033 — Parse Android package diagnostics using observed platform fields

- **Date:** 2026-12-25
- **Affected validation:** Package identity diagnostics, PR #68.
- **Observed failure:** The script expected a `userId=` field in `dumpsys package`, but the observed output exposed `appId=`.
- **Root cause:** The diagnostic parser assumed a field name not present in the target platform output.
- **Responsible layer:** Android shell diagnostics.
- **Correction:** Parse the observed `appId=` field and keep package-presence checks explicit.
- **Regression:** `run_force_stop_persistence.sh` validates package identity before and after process death.
- **Evidence:** Run 51788632219; final passing run [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894).
- **General lesson:** Build platform diagnostics from actual command output; do not substitute familiar field names.
- **Status:** Closed for the tested Android image.

## CL-034 — Pass state explicitly across runner and shell boundaries

- **Date:** 2026-12-25
- **Affected validation:** Android emulator workflow, PR #68.
- **Observed failure:** `TEST_DST` was empty in a later runner invocation.
- **Root cause:** State set in one shell/runner process was assumed to survive into a separate invocation.
- **Responsible layer:** CI workflow / shell process boundary.
- **Correction:** Keep the sequence in one orchestrator and pass required paths/identifiers explicitly; validate required inputs before running.
- **Regression:** `run_force_stop_persistence.sh` receives the target project path explicitly and fails early for missing inputs.
- **Evidence:** Run 51702948014; final passing run [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894).
- **General lesson:** Shell-local exports are not workflow-wide state; use explicit parameters or durable handoff files.
- **Status:** Closed for the tested workflow.


## CL-035 — Recover the Android Activity before preparing the UI fixture

- **Date:** 2026-12-25
- **Affected validation:** Android real-tap instrumentation, PR #71.
- **Observed failure:** `saveAndDeleteButtonsRespondToRealDeviceTaps` timed out waiting for the note created by the Save button.
- **Root cause:** The test populated the WebView form and only then called `recoverTransientLauncherAnr`. When the launcher ANR was present, recovery relaunched `MainActivity`, replacing the WebView document and discarding the prepared form values. The later real tap therefore submitted an empty required title.
- **Responsible layer:** Android UI instrumentation / test sequencing.
- **Correction:** Detect and recover the launcher ANR first, wait for the relaunched WebView session to become authenticated, then populate the form and tap Save.
- **Regression:** `ActivityLifecycleAndTouchTest.saveAndDeleteButtonsRespondToRealDeviceTaps`.
- **Evidence:** PR #71 run [51811854634](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51811854634), attempt 1; XML reports the Save assertion timeout, and the test source shows recovery relaunched MainActivity after form population.
- **General lesson:** Complete any lifecycle recovery before creating transient UI state that the recovery can destroy.
- **Status:** Fix implemented; CI verification pending.

## CL-036 — Convert WebView CSS coordinates to physical Android screen coordinates

- **Date:** 2026-12-25
- **Affected validation:** Android native picker instrumentation, PR #71.
- **Observed failure:** `webViewPhotoInputOpensNativeAndroidDocumentPicker` did not bring the resolved picker handler to the foreground.
- **Root cause:** The DOM-derived fallback tap used `getBoundingClientRect()` CSS pixels multiplied only by `WebView.getScale()`. `UiDevice.click()` expects physical screen pixels, so the conversion omitted Android display density when accessibility nodes were unavailable.
- **Responsible layer:** Android WebView accessibility / UI test harness coordinate conversion.
- **Correction:** Multiply CSS coordinates by `displayMetrics.density * webView.getScale()`, then add the WebView screen origin.
- **Regression:** `WebViewNotesE2ETest.tapNativeButton` and `webViewPhotoInputOpensNativeAndroidDocumentPicker` retain a real UiDevice tap and assert that the native picker opens.
- **Evidence:** PR #71 run [51811854634](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51811854634), attempt 1; the picker test's fallback path did not trigger the Activity, while the camera test's native accessibility-node tap succeeded.
- **General lesson:** Coordinate spaces must be converted explicitly between CSS pixels, density-independent pixels and physical Android screen pixels.
- **Status:** Fix implemented; CI verification pending.


## CL-037 — Use one authoritative Android ABI selector

- Date: 2026-12-25
- Affected validation: Android APK size optimization, PR #71.
- Observed failure: Gradle first rejected overlapping NDK ABI filters and ABI splits. Removing the NDK filters then caused Chaquopy to reject the build because the debug variant requires ndk.abiFilters.
- Root cause: The Android template tried to select the same ABIs through two mechanisms, while Chaquopy independently requires the NDK filter mechanism.
- Responsible layer: Android Gradle configuration / Chaquopy build integration.
- Correction: Keep ndk.abiFilters as the only selector and parameterize its value with -PlumosAbis; invoke separate builds for ARM64 and x86_64.
- Regression: lab/adapters/android-webview/tests/test_abi_packaging.py checks the single parameterized selector and both workflow build invocations.
- Evidence: PR #71 runs [51825587970](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51825587970) (overlapping selectors) and [51825799331](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51825799331) (Chaquopy-required NDK filters).
- General lesson: When a build plugin imposes a required configuration mechanism, keep it as the single source of truth and parameterize its inputs instead of layering a competing selector.
- Status: Per-invocation ABI selection implemented; CI verification pending.

## CL-038 — Build Chaquopy APKs separately for each target ABI

- Date: 2026-12-25
- Affected validation: Android artifact packaging for the physical phone and CI emulator, PR #71.
- Observed failure: A universal APK contained both ARM64 and x86_64 native libraries, increasing the user's download size; Android ABI splits were incompatible with Chaquopy's required NDK filters.
- Root cause: The same build output was being used for two different runtime architectures.
- Responsible layer: Android build pipeline / artifact packaging.
- Correction: Build the x86_64 variant first for emulator installation and instrumentation, then build a separate arm64-v8a variant for the user-facing artifact. Publish only the ARM64 APK and checksum; keep the x86_64 APK in the runner's temporary directory.
- Regression: The Android workflow must use -PlumosAbis=x86_64 for emulator build/test and -PlumosAbis=arm64-v8a for the downloadable APK; test_abi_packaging.py verifies the two paths remain separate.
- Evidence: PR #71 runs [51825587970](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51825587970) and [51825799331](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51825799331) informed the final design.
- General lesson: Keep architecture-specific build outputs isolated and publish only the variant needed by the recipient.
- Status: Implementation committed; CI verification pending.


## CL-039 — Map DOM tap coordinates through the measured WebView viewport

- **Date:** 2026-12-25
- **Affected validation:** Android native photo picker and camera instrumentation, PR #71.
- **Observed failure:** Run [51826125066](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51826125066) passed 8/10 instrumentation tests. Both photo-control tests failed in the DOM-derived real-tap fallback. The per-test logcat gives the decisive diagnostic: `UiDevice: Cannot click. Point (1593, 3221) is outside display (1080, 2340).`
- **Root cause:** The fallback multiplied CSS coordinates by Android display density and `WebView.getScale()`. In this WebView configuration that overestimated the CSS-to-screen factor, producing coordinates beyond the physical display. The previous density-times-scale conversion rule in CL-036 is superseded.
- **Responsible layer:** Android WebView accessibility fallback / instrumentation coordinate mapping.
- **Correction:** Use the actual measured WebView width divided by DOM `window.innerWidth` as the CSS-to-screen ratio; add the WebView screen origin; assert the computed point is inside both the WebView and the physical display before dispatching the real `UiDevice.click()`. Include coordinate and bounds diagnostics in assertion failures.
- **Regression:** `WebViewNotesE2ETest.tapNativeButton`; require both `takePhotoLaunchesTheNativeSystemCamera` and `webViewPhotoInputOpensNativeAndroidDocumentPicker` to pass and confirm that native camera/picker UI appears.
- **General lesson:** Coordinate conversion must use the actual source and destination viewport geometry. Combining scale factors without checking the resulting point against screen bounds can silently create invalid automation coordinates.
- **Status:** Correction committed on PR #71; CI validation pending.


## CL-040 — Keep the force-stop harness aligned with the emulator ABI artifact path

- **Date:** 2026-12-25
- **Affected validation:** Android host-side force-stop persistence orchestration, PR #71.
- **Observed failure:** Run [51833240029](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51833240029) passed all 10 instrumentation tests, including the prepare and verify phases, but the subsequent host-side orchestrator failed at line 11 while trying to install `$RUNNER_TEMP/apk/lumos-field-notes-reference-debug.apk`.
- **Root cause:** The ABI packaging change renamed and relocated the emulator APK to `$RUNNER_TEMP/emulator-apk/lumos-field-notes-x86_64-debug.apk`, but the persistence script retained the old universal-APK path. The package was absent after instrumentation cleanup, so the fallback install path was exercised.
- **Responsible layer:** Android CI workflow staging / host-side persistence harness.
- **Correction:** Point the harness fallback install to the x86_64 emulator APK. Keep the ARM64 APK exclusively for the user's physical device. This install occurs before creating test data; the prepare → force-stop → relaunch → verify sequence remains uninterrupted and contains no reinstall.
- **Regression:** `test_abi_packaging.py` now asserts the force-stop harness references the emulator APK path and rejects the obsolete universal APK path. The full workflow must complete the host-side persistence sequence.
- **General lesson:** Artifact naming and locations are interfaces between build and test orchestration; update every consumer when packaging outputs change, and keep install operations outside the data-preservation interval.
- **Status:** Correction committed on PR #71; CI validation pending.


---

## Cierre del Bloque 2 — Android, seguridad y persistencia (2026-12-25)

**Estado:** Cerrado con excepción MEmu documentada. Android CI [51834463118](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118) y contratos/generador [51834463124](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463124) terminaron con éxito en sus tres trabajos respectivos. Commit validado: `ccd4b8b308b600a79580c3c5a26161e1ad569c5e`.

La suite Android final aprobó 10/10 pruebas. El orquestador externo completó `createPersistentNoteBeforeExternalForceStop` (1/1), detención externa y relanzamiento sin reinstalar, y `noteSurvivesExternalForceStopAndFreshProcess` (1/1). UID observado: `10211`. También pasaron pulsaciones UIAutomator, selector nativo, cámara, CRUD autenticado y adjuntos privados. El usuario confirmó que el APK ARM64 ligero se instaló y funcionó correctamente en su Xiaomi Redmi 10.

APK: 24.138.700 bytes; SHA-256 `5cae5ebe1aaf057b49db040f14acd389d02e1454825b5a994940cf9c2351340d`. Artifact ARM64: [17867637025](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17867637025). Reporte: [17868285480](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17868285480).

**Excepción:** MEmu no estuvo disponible y no se ejecutó. No se afirma que haya pasado; queda registrado como validación adicional no realizada. La aceptación del bloque se basa en CI/emulador Android y en la prueba física confirmada por el usuario.

### Cierre de lecciones CL-035 a CL-040

- **CL-035 — Cerrada:** recuperación de ANR y relanzamiento de Activity antes de preparar el formulario; la suite final aprobó las pulsaciones reales.
- **CL-036 — Supersedida:** la conversión densidad × escala de WebView no es vigente; se reemplazó por la medición real del viewport en CL-039.
- **CL-037 — Cerrada:** un único selector ABI parametrizado evita conflicto entre `ndk.abiFilters`, splits y Chaquopy.
- **CL-038 — Cerrada:** builds separados ARM64/x86_64 permiten probar en emulador y entregar sólo el APK ARM64 ligero.
- **CL-039 — Cerrada:** el tap usa ancho real del WebView dividido por `window.innerWidth`, suma origen físico y valida límites; selector y cámara pasaron.
- **CL-040 — Cerrada:** el harness usa el APK x86_64 correcto y completa preparación → force-stop → relanzamiento → recuperación sin reinstalar durante el intervalo.

Evidencia común: [run Android #51834463118](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118), reporte [17868285480](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51834463118/artifacts/17868285480) y confirmación física del usuario. Los diagnósticos previos permanecen conservados para evitar repetir los mismos errores.


## Cierre de integración PR #71 y PR #72 — 2026-12-25

La documentación de integración queda reconciliada con el estado real de GitHub:

- PR #71: fusionado en `main`, commit `542654b066c29d11b542f1effccc70674c6edd95`.
- PR #72: fusionado en `main`, commit `d4226ca44ba417690b1a77453d10b1a93438ca19`; HEAD verificado de `main`.
- Android CI [run #51849837011](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849837011), intento 2: los tres trabajos (Field Notes reference, Hello Lumos independiente y notificación) finalizaron en success. El primer intento falló por Binder/memoria del emulador; el reintento del job afectado pasó. No se identificó un defecto reproducible del producto, por lo que el evento se registra como incidencia operacional y no genera CL-041.
- La corrida de fábrica [#51849713438](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849713438) aprobó 104 pruebas del laboratorio.
- MEmu permanece **NO VERIFICADO**. No inferir su resultado a partir de CI ni de la validación física en Xiaomi Redmi 10.
- PR #30 sigue abierto en borrador y fuera de `main`; no fue modificado.

**Auditoría de catálogo:** `lab/knowledge/lessons.json` contiene CL-001 a CL-040 (40 registros). Este historial humano contiene CL-001 a CL-040 (40 encabezados); CL-016, CL-017 y CL-018 fueron restauradas aquí desde sus registros estructurados, que ya existían en el JSON. No se eliminaron ni se renumeraron lecciones.
