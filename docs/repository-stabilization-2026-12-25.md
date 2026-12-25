# Repository stabilization — 2026-12-25

## Purpose

Freeze a traceable baseline after the Android WebView reference path was validated on CI and on the user's physical Xiaomi Redmi 10. This document is an inventory and handoff note, not a declaration that every planned factory capability is complete.

## Consolidated baseline

- PR #68 — `test(android): verify force-stop persistence and controlled errors` — merged to `main`.
- Merge commit: `b00b6ba48c7a5a10e446abc9b028b4bc4458f27b`.
- PR head: `2020ca9bc69538b260e83ea0c77a1c005626b933`.
- Pre-merge validation: [Android CI run 51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894), success.
- Scope proven by that run: Field Notes Android instrumentation and independent Hello Lumos workflow, including camera, native photo picker, UIAutomator taps, photo attachment CRUD, Activity lifecycle, authenticated API and controlled errors, plus force-stop/relaunch persistence without reinstall.
- Physical validation: user confirmed the application/photo-picker flow works on Xiaomi Redmi 10.
- No branch was deleted during consolidation.

## Post-merge verification

The merge triggered fresh workflows on `main`:
- Android reference workflow: run 51805453112.
- Generic contract/generator workflow: run 51805530718.

Their final conclusions must be checked in GitHub Actions before declaring the post-merge baseline fully green. The earlier PR run is successful evidence for the exact PR head; post-merge runs independently validate the resulting main history.

## Open work

| Item | State | Handling |
|---|---|---|
| PR #30 — `feat/kotlin-compose-starter` | Open, draft | Keep isolated; it targets `feat/python-web-starter`, not `main`. Its dependency chain is not part of the stable baseline. Do not merge or delete. |
| Security hardening beyond current authenticated loopback checks | Not closed by this Android validation | Track as a separate future validation block. |
| Generic creation/modification/recovery capability breadth | Partially implemented with explicit boundaries in `docs/factory-capability-status.md` | Validate capability-by-capability; do not infer universal behavior from the reference app. |
| MEmu validation | Not established by CI or Redmi 10 confirmation | Keep separate; do not claim it passed. |

## Branch inventory and disposition

Snapshot at the time of inventory: 43 branches including `main` (42 non-main branches).

### Stable integration history

These branches correspond to PRs already merged into `main`. They are historical integration refs; preserve them for traceability until a separate branch-retention decision is approved:

- `audit/decouple-notes-workflows`
- `docs/continuous-learning-loop`
- `docs/lumos-mission-charter`
- `feat/adapter-aware-modify-plans`
- `feat/adapter-registry-routing`
- `feat/android-camera-capture`
- `feat/android-note-photo-attachments`
- `feat/chatgpt-hosted-readonly-dashboard`
- `feat/complete-create-modify-recover`
- `feat/complete-factory-capabilities`
- `feat/continuous-learning-system`
- `feat/conversational-brief-intake`
- `feat/durable-project-registry`
- `feat/github-handoff-engine`
- `feat/integrated-generic-project-workspace`
- `feat/lab-ui-live-projects`
- `feat/lab-ui-project-api`
- `feat/live-corrections-resume`
- `feat/lumos-lab-mobile-ui`
- `feat/register-contract-api`
- `feat/register-contract-to-project-store`
- `feat/staged-approval-checkpoints`
- `fix/android-server-lifecycle`
- `fix/android-smoke-test-script`
- `security/android-webview-api-auth`
- `test/android-force-stop-and-error-e2e`
- `test/android-lifecycle-touch`
- `test/android-webview-e2e`
- `test/whatsapp-bulk-adapter-contract`

### Closed, superseded, or unmerged historical work

These refs remain in GitHub but are not part of the open-PR queue. Preserve until their contents and ancestry are reviewed before any deletion:

- `docs/chatgpt-hosted-lumos-architecture`
- `feat/conversational-backend`
- `feat/creation-e2e-smoke-validation`
- `feat/domain-neutral-webview-runtime`
- `feat/existing-project-inspection`
- `feat/python-web-starter`
- `feat/python-webview-starter-generator`
- `feat/python-webview-starter-integrated`
- `feature/existing-project-modification`
- `fix/android-webview-detach-before-destroy`

### Active draft, deliberately isolated

- `feat/kotlin-compose-starter` — PR #30, draft, based on `feat/python-web-starter`. Not merged, not part of the baseline.

### Default branch

- `main` — protected operational baseline; all changes require the user's explicit authorization before merge.

## Continuous-learning database

The Android force-stop, picker and instrumentation investigation has been added to the machine-readable catalog `lab/knowledge/lessons.json` as CL-027 through CL-034, and expanded in `docs/learning-log.md`.

The new entries cover:
- host-side orchestration for force-stop and fresh-process verification;
- preventing reinstall/deploy steps between persistence phases;
- Android 11+ package visibility for implicit intent handler queries;
- testing picker behavior without hardcoding an OEM package;
- staging shared tests into the generated `androidTest` source set;
- separating transient emulator launcher ANRs from app failures;
- parsing actual `dumpsys package` fields such as `appId=`;
- passing state explicitly across shell and runner boundaries.

The catalog loader and its unit tests remain the machine-readable validation contract. The two documentation files are complementary: JSON is consumed by automation; the Markdown log preserves the investigation narrative and root-cause evidence.

## Branch-retention rule

No branches were deleted or force-updated as part of this stabilization. Merged branches, closed historical branches and the active draft remain available. A future cleanup should be a separate reviewed operation with an explicit keep/archive/delete list and user approval.
