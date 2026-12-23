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


## Follow-up evidence: camera selector remains intermittent

- Run 51397467449 with the detach correction passed 7/7; no attached-WebView warning and no Pixel Launcher ANR were present.
- Control run 51397961424 with the old teardown code also passed 7/7, but emitted nine attached-WebView warnings.
- Run 51397752729 with the old teardown code failed only `takePhotoLaunchesTheNativeSystemCamera` (6/7).
- Follow-up run 51398756154 with the detach correction failed the same accessible `Take photo` lookup (6/7). It had no attached-WebView warning and no Pixel Launcher ANR; Chromium renderer termination messages remained.

Conclusion: detaching before destroy fixes the concrete attached-view lifecycle warning and has a 7/7 passing run, but it does not fix the independent intermittent camera accessibility lookup. A diagnostic update now includes the native accessibility hierarchy in the failure output (CL-021). The selector issue remains open until that evidence identifies the failing layer.


## Diagnostic helper compile correction

The first hierarchy-capture implementation used `java.nio.file.Files.readString`. Android run 51400019214 failed before instrumentation because that method was absent from the Android platform stubs used for test compilation, despite the JDK 17 runner. The helper now reads the temporary XML using `FileInputStream` and `ByteArrayOutputStream` (CL-022). The hierarchy-capture behavior remains pending a fresh Android run.


## Hierarchy evidence confirms an emulator ANR overlay

Run 51400610211 failed 3/7 after the Android-compatible hierarchy capture compiled. For the missing Save note, Choose photos and Take photo controls, the captured active hierarchy showed package `com.android.systemui` and the system dialog `Pixel Launcher isn't responding`. The app's WebView controls were absent because the emulator was displaying the launcher ANR surface. This matches the existing CL-016 classification and must not be treated as an application selector defect.

The separate run 51398756154 failed only the camera lookup without a Pixel Launcher ANR, so that non-ANR failure mode remains open. The helper now logs `UiDevice.getCurrentPackageName()` as well as the hierarchy, and the Save test uses the same shared diagnostic path. Fresh CI validation is pending.


## Non-ANR accessibility failure: app remains foreground

Run 51401846032 failed the Choose photos and Take photo native lookups while `UiDevice.getCurrentPackageName()` still returned `org.lumos.generated`. The hierarchy contained the WebView and Saved notes section, but not the two photo-action buttons; no Pixel Launcher ANR dialog was present. This is distinct from the system-UI ANR in run 51400610211.

The tests now focus the DOM button after scrolling, wait briefly for UIAutomator idle, and capture the element's text, aria-label, hidden state, computed display/visibility/opacity, focus state, bounding rectangle and viewport when the native tap still fails. The next CI result will show whether focusing the DOM element refreshes the WebView accessibility tree.


## Teardown ordering refinement
A follow-up code review found that the loopback Python server was stopped before WebView loading was halted. The Activity now stops loading, detaches and destroys the WebView, then stops the Python server. This avoids active WebView requests racing server shutdown. The updated ordering is included in the next Android CI run.


## Renderer restart evidence from run 51406353279
The Field Notes suite passed 6/7. The only failure was the native Take photo lookup. DOM diagnostics proved the button was visible, focused and within the viewport; the foreground package was still org.lumos.generated. The hierarchy showed the WebView and Saved notes section but omitted the entire upper form. Per-test logcat recorded a Chromium renderer crash immediately before a replacement sandboxed renderer started. There was no Pixel Launcher ANR overlay. This is a third distinct failure class (renderer restart / accessibility-tree refresh), separate from launcher ANR and ordinary viewport visibility. The next step is to compare another full instrumentation run before changing production UI or test selectors.


## CI emulator contention mitigation
The Field Notes and generic Hello Lumos Android jobs are now serialized: the generic job waits for the Field Notes job to finish, but uses `if: always()` so its independent result is still collected if Field Notes fails. This avoids running two emulator/Chromium instrumentation workloads concurrently on separate runners during the same workflow, reducing shared-runner resource pressure while preserving independent coverage.


## Run 51409491103 — two missing native photo controls after shared-host migration
The shared-host migration passed its Python authentication/CRUD/photo unit tests and both APKs compiled. The Field Notes Android suite passed 5/7: the Choose photos and Take photo buttons were visible, focused and within the WebView viewport according to DOM snapshots, but neither appeared in the native accessibility hierarchy. The first failure had no renderer crash; the second followed a Chromium renderer crash and replacement process. No Pixel Launcher ANR was present. The test helper now requests layout, invalidates WebView and sends TYPE_WINDOW_CONTENT_CHANGED before native lookup. This mitigation is pending CI; no app-level click fallback was added.
