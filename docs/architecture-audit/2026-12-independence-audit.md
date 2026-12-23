# Lumos App Lab — independence audit

Audit snapshot: 2026-12-23

## Scope and safety

This audit examines the Lumos App Lab repository and uses WhatsApp Bulk only as an external architecture/technology contrast. No WhatsApp Bulk source is copied into this repository. No changes are made to `main`, and no existing PR is merged or closed.

## Verified baseline

- Default branch `main`: `94dec7203ff4e9fb828d74e59a9c083f3834bcb1`.
- The Android reference implementation is available on the stacked PR #9 head `d59a7064c8cd859125e2da44ab9de888ed9cc40`.
- The approved mobile Lab UI is on PR #10 head `d63c302e526b18f993df7398eead0e30bd4e9e38`, stacked on PR #9.
- PR #11 (`d479ebb3a31a826c2b23b4cc3384e5956c1ebd17`) is independently based on `main`; it adds a modification contract/plan but does not execute arbitrary repository changes.
- Eleven PRs are open (#1–#11). PRs #1–#10 form multiple stacked lines; PR #11 is independent.

## Confirmed coupling

1. `.github/workflows/lab-project-contract.yml` previously validated an arbitrary dispatch-selected contract and then unconditionally invoked the Field Notes generator. It asserted Field Notes-specific photo capability IDs and report text.
2. `.github/workflows/lab-android-webview.yml` always generated `simple-field-notes.project.json`, copied that frontend into the Android template, and ran Field Notes CRUD/photo/camera tests. It is a reference-app end-to-end workflow, not a generic Android project workflow.
3. `lab/engine/generate_web_python.py` implements a notes-specific store, schema, routes and UI. Its unit tests explicitly assert that unrelated domains are rejected. This is a legitimate specialized generator, but not a general generator.
4. Android instrumentation contains both reusable harness concerns (lifecycle, session authentication, real taps, native picker/camera) and Field Notes domain tests. These responsibilities need separate suites/contracts.
5. The UI under `lab/ui/` is a separate product shell. PR #10 documentation explicitly says its fixtures are not live projects; it has no persistent project database, AI provider, GitHub synchronization or durable activity service.
6. The v1 project contract is more general than the currently implemented create generator. A technology stack value alone does not imply that a matching generator/build adapter exists.

## Failure evidence inspected

PR #10 Android workflow run `51258560590` built and uploaded an APK but failed at `:app:connectedDebugAndroidTest`. Its downloaded instrumentation XML reports 3 failures among 7 tests:
- `saveAndDeleteButtonsRespondToRealDeviceTaps`: the accessibility hierarchy showed the Android system dialog “Pixel Launcher isn't responding”; classify as emulator/system UI instability, not a proven app defect.
- `webViewPhotoInputOpensNativeAndroidDocumentPicker`: exact accessible control “Choose photos” not found.
- `takePhotoLaunchesTheNativeSystemCamera`: exact accessible control “Take photo” not found.

The latter two require a separate diagnosis; they are not dismissed as emulator noise. The APK and test report artifacts were retained.

## Architectural boundaries to enforce

- Core engine: project identity, requirements, capabilities, planning, lifecycle/state, orchestration, evidence and learning.
- Technology adapters: generator, build, platform APIs and test harnesses behind explicit contracts.
- Product projects: independent source repositories, domain models, dependencies, workflows, secrets and release decisions.
- Reference projects (such as Field Notes) remain valuable fixtures, but their requirements must not be mandatory for generic validation.
- WhatsApp Bulk remains in its own repository and supplies a Kotlin/Compose independence test case only.

## Correction sequence and acceptance criteria

### A. Workflow decoupling
- Generic contract validation accepts valid project contracts without invoking a domain-specific generator.
- Field Notes generator regression runs only against its named fixture and asserts its own capabilities.
- Android WebView workflow is named and reported as the Field Notes reference-app E2E workflow.
- A future generic Android build workflow must accept an adapter/project input and must not hardcode notes routes, selectors or fixtures.

### B. Adapter contracts
- Define adapter metadata: supported stacks/platforms, capabilities, inputs, outputs, toolchain, build/test commands and evidence schema.
- Reject unsupported stack/domain combinations before generation/build.
- A Kotlin/Compose project must never be sent to the Python/WebView notes generator.

### C. Project lifecycle and persistence
- Persist project ID, repository URL, branch/commit, contract version, chosen adapter, approved decisions, current task, test/build evidence, known failures and next action.
- Resume from stored repository/evidence state, not sessionStorage or reconstructed chat text.
- Record immutable events for changes, tests, failures, root causes, fixes and reusable lessons.

### D. Creation and modification
- Test a new non-notes project through intake, validation, adapter selection, generation, build, tests and artifact evidence.
- Test modification in an isolated branch of an independent repository; preserve existing tests and produce a reviewable diff.
- Do not claim arbitrary-repository modification until the actual edit/build/test loop passes.

### E. APK recovery
- Inspect a sample APK and produce a report covering package metadata, SDK/ABI, manifest, resources, assets, native libraries, bytecode and recoverability.
- Clearly label reconstructed output; never promise original source recovery.
- Exclude secrets and private user data from public artifacts.

### F. Security, reproducibility and provenance
- Pin dependencies/toolchains/actions where feasible.
- Keep real user data and signing secrets out of CI artifacts.
- Bind each artifact to source commit, environment, dependency set, test report and SHA-256.
- Keep emulator, UIAutomator, WebView E2E and physical-device evidence distinct.

## Current conclusion

Lumos is a useful prototype and a tested Field Notes vertical slice, but is not yet a reusable multi-project laboratory. The first safe correction is to make workflow responsibilities honest and separate generic contract validation from Field Notes generator/reference-app regression. Subsequent work must establish adapter contracts and durable project lifecycle before expanding generators.


## Adapter routing correction (branch `feat/adapter-registry-routing`)

- Added an explicit `lab/adapters/registry.json` capability registry.
- Added optional `project.domain` to the project contract; the Field Notes fixture is explicitly `local-notes`.
- The planner now resolves by stack, platform, domain, frontend and backend.
- The implemented `python-webview` adapter is restricted to the `local-notes` domain and declares its generator and stages.
- `kotlin-compose` is registered as `planned`, with no executable generator or build pipeline. The planner reports the limitation and does not schedule Python/WebView generation.
- Unknown domains do not fall back to Field Notes.
- Regression tests cover Kotlin/Compose routing and unknown-domain rejection.

Validation status: source changes are committed on an isolated branch; GitHub Actions validation is pending. This is not yet evidence of a working Kotlin/Compose generator or an end-to-end non-notes app.


## External project comparison — WhatsApp Bulk

Repository inspected at commit `c2ac66da963253c33a41ab12caf3a1bdc2be415b`; no files were copied or modified.

- The actual application source is Kotlin + Jetpack Compose, with an Android `ComponentActivity` and a static Compose home screen. The visible campaign/destination/queue cards are placeholders; the primary action has no implementation yet.
- Build configuration uses Android Gradle Plugin 8.10.1, Kotlin/Compose plugin 2.1.20, Java 17, compile SDK 36 and min SDK 30.
- The app Gradle dependencies contain Compose/AndroidX and JUnit, but no Room dependency. The README and architecture/database documents describe Room/SQLite as planned, not implemented.
- The only current unit-test source is the generated ExampleUnitTest; the workflow runs unit tests, lint and debug APK assembly, then uploads the APK.
- Therefore WhatsApp Bulk currently proves that a separate Kotlin/Compose Android repository and its own CI/build lifecycle exist. It does not yet prove a completed campaign workflow, persistent Room model, destination handling, or a reusable Kotlin generator in Lumos.

Adapter implication: Kotlin/Compose is a valid distinct target stack, but Lumos must keep it explicitly unavailable for automated generation until it has an implemented generator/build contract and tests. The registry entry is intentionally marked `planned`, not `implemented`.


## Existing-project modification boundary — PR #11

PR #11 remains an independent draft based directly on `main`; it is not included in the PR #12 → PR #13 branch chain.

Its current `brief.mode=modify` plan adds inspection, impact analysis, preservation of tests, minimal changes and repository-native test/build stages. However:
- It returns `resolved_adapter` directly from the requested stack without consulting the adapter registry.
- It describes `apply_minimal_approved_changes` as a planned stage but does not implement repository checkout/edit/commit execution.
- Its own PR description correctly states that source changes and platform builds still happen in the target repository workflow and require review.

Integration requirement: before any modification executor is built, the modify planner must use the same adapter capability registry and refuse unsupported stack/platform combinations. The PR topology must also be reconciled so the schema and planner changes from PR #11 and PR #12 are not silently lost or duplicated.


## CI evidence update

- PR #13 run `51397752714`: generic contract validation, learning catalog tests, Lab UI tests, registry schema/routing regressions, and the dedicated Field Notes generator regression all completed successfully.
- A follow-up run `51397961346` was triggered after correcting workflow path filters to watch both the adapter registry and its schema. Its generic validation job completed successfully; the generator regression was still running at the time of this audit update.
- Android reference-app runs `51397752729` and `51397961424` were still running at the time of this update. Their outcome is not yet counted as pass/fail.
- The WebView teardown fix is being evaluated separately in PR #14; its Android instrumentation run `51397467449` had not completed yet.

These results validate the Python planner/registry tests and Field Notes generator path only.
- Follow-up run `51397961346` completed successfully for both generic contract validation and Field Notes generator regression after the workflow path-filter correction, including the adapter registry and its schema.
 They do not validate a Kotlin/Compose generator or complete a non-notes application.


## Capability matrix — current evidence

| Capability | Classification | Evidence / limit |
|---|---|---|
| Generic project contract validation | Implemented, tested | CI run 51397961346 passed contract, Lab UI and registry tests. |
| Adapter registry and create-plan routing | Implemented, tested for current cases | Python/WebView resolves only for local-notes; Kotlin/Compose and unknown-domain regression tests pass. |
| Python + WebView source generation | Implemented, specialized | Field Notes fixture generation and generated tests pass; not a general-purpose app generator. |
| Android WebView packaging | Implemented for reference app | APK builds; instrumentation is still under investigation and physical-device evidence is separate. |
| Kotlin + Jetpack Compose generation | Not implemented | Registry status is planned; no Lumos generator or build adapter exists. |
| Existing-project modification | Contract/plan only | PR #11 does not execute checkout, edits, commits or target-repository tests. |
| Lumos workspace UI | Prototype | Static fixtures; prompts are local session drafts; project/activity API returns 404. |
| Durable project registry and resume | Not implemented | No persistent project database or event/evidence store is connected to the UI. |
| APK inspection/recovery | Not implemented | No executable inspection/reconstruction workflow demonstrated. |
| Security/provenance | Partial | Android session token, FileProvider and checksum exist; artifact provenance, toolchain pinning and multi-project privacy evidence remain incomplete. |
| WhatsApp Bulk as independent target | Partial external reference | Separate Kotlin/Compose repo and build workflow; app functionality and Room persistence are still planned. |

The lab is therefore not yet an end-to-end multi-project factory. The validated boundary is contract validation + adapter selection for the current Field Notes reference case; other stacks must remain blocked until their adapter pipelines are implemented and tested.


## Contract-driven Python/WebView starter adapter

The adapter registry now distinguishes the specialized Field Notes generator from a generic starter:
- `python-webview` remains restricted to the `local-notes` domain.
- `python-webview-starter` supports `general-mobile` contracts using the same Python/WebView stack and generates a neutral shell plus authenticated local API.
- `lab/examples/hello-lumos.project.json` is the starter fixture. The Android workflow generates its server and web UI from this contract before assembling the APK.
- The generic generator explicitly reports that business workflows, domain persistence and production release configuration are not implemented.

This is the first contract-to-generated-APK vertical slice for a domain other than Field Notes. It does not mean every domain can be generated fully from requirements; unsupported or unimplemented domain behavior remains visible as work to be done.


## Android Notes host migration

The Field Notes Android template has now been split into:
- Shared transport: `runtime/loopback_host.py` owns loopback binding, Bearer authentication, static asset delivery, request limits, API dispatch and Activity-token lifecycle.
- Domain adapter: `template/app/src/main/python/notes_api.py` owns Notes/Photo SQLite schema, validation, CRUD and private photo files.
- Composition wrapper: `server.py` binds the Notes dispatcher to the shared host while retaining the existing Activity entry points.

The generic Hello Lumos starter uses the same transport with a different API dispatcher and no Notes tables. The existing Notes authentication, CRUD, photo and server lifecycle tests remain the regression gate. The separate non-Android generator `generate_web_python.py` still emits its own server implementation; whether to migrate it onto the same host remains open.
