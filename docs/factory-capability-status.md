# Factory capability status

This document describes what the current code can execute, not the long-term mission.

| Capability | Implemented and verifiable now | Explicit boundary |
|---|---|---|
| Create | Contract validation; adapter resolution; domain-neutral Python/SQLite web CRUD generation from typed entities and fields; SQLite persistence; browser UI; local project versioning and registry/evidence records. | The CRUD adapter does not infer arbitrary complex workflows, relational business rules, authentication, multi-user authorization or production deployment. Android WebView remains a starter scaffold; Kotlin/Compose and other unimplemented adapters are blocked. |
| Modify | Read-only source inventory; common stack markers; file hashes; Git revision/dirty-state capture; isolated local worktree creation; reviewed unified-diff application; stale-base and publication-manifest validation; ChatGPT GitHub handoff for branch/file/PR operations. | The local patch executor does not generate a patch, run untrusted project code, commit or push. Remote writes are performed by ChatGPT through the authorized GitHub connection. Client build/tests are only verified when that repository's own Actions actually run. |
| Recover | APK structure/hash inventory; safe extraction of packaged assets, resources, DEX and native components; zip-slip/symlink/size guards; selected binary-manifest metadata and permission decoding; optional explicitly requested JADX decompilation and Apktool resource decoding/rebuild attempt; recovery report and per-file hashes. | Decompiled output is not original source. DEX/native code cannot be reliably restored to original source. Full resource-table decoding depends on external tools. An Apktool rebuild is a repackaged APK, not restoration of the original source project; broader project reconstruction still requires analysis, dependency/build reconstruction and validation. |

## Evidence rules

- A passing Lumos Lab CI run validates the Lab code and its tests, not an arbitrary client application.
- A generated CRUD app is validated by generated-code tests and HTTP CRUD integration tests; this does not prove production readiness.
- A local patch-application result is not a remote commit or PR.
- A GitHub file write is not a client build/test.
- APK extraction or decompilation is not proof of a reproducible, buildable recovered application.
- No default branch is changed and no PR is merged by the Lab workflow without explicit authorization.

## Android WebView reference validation — 2026-12-25

The Android WebView reference path is now verified beyond compilation:

- GitHub Actions run [51799038894](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51799038894) passed the Field Notes instrumentation job and the independent Hello Lumos job.
- Instrumentation covers real UIAutomator interaction, native camera launch, native photo document picker, private photo attachment CRUD, Activity lifecycle, authenticated loopback API behavior, controlled HTTP errors, and persistence across an external `adb force-stop` followed by a fresh process launch without reinstalling.
- The user confirmed the same working photo-picker/application flow on a physical Xiaomi Redmi 10.
- PR #68 was merged to main as commit `b00b6ba48c7a5a10e446abc9b028b4bc4458f27b`.

This is evidence for the tested Android WebView reference template and device path. It does not establish universal support for every Android OEM/version, every generated app, MEmu, production distribution, or every native Android stack. Kotlin/Compose remains a separate draft adapter, not part of the verified default path.

## Block 3 — generic factory verification (2026-12-25)

The work introduced on `feat/block-3-factory-verification-final` adds reproducible tests for a natural-language-derived inventory contract and a functional change applied to a generated application in a separate Git worktree. It also adds bounded Android binary XML manifest metadata decoding to APK inspection and records a real APK inspection/extraction report. This work is now integrated into `main` through PR #72 (merge commit `d4226ca44ba417690b1a77453d10b1a93438ca19`).

See [Block 3 verification](block-3-verification.md) and [real APK report](evidence/block-3-apk-inspection.json). The factory contract/generator workflow [#51849713438](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849713438) passed: 104 Lab tests, including the new creation, isolated modification and binary-manifest tests, plus the specialized generator regression. The subsequent Android validation [run #51849837011](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849837011), attempt 2, passed all three jobs (Field Notes reference, independent Hello Lumos and notification) after a transient Binder/emulator-memory failure in the first attempt.

Current boundaries remain: generic Python/SQLite web CRUD is the only full domain-neutral application generator; Android WebView is a starter scaffold; remote GitHub operations are ChatGPT-hosted; optional JADX/Apktool are environment-dependent. This is not universal multi-stack generation.


## Integration and remaining external verification — 2026-12-25

- PR #71 is merged to `main` as `542654b066c29d11b542f1effccc70674c6edd95`.
- PR #72 is merged to `main` as `d4226ca44ba417690b1a77453d10b1a93438ca19`; this is the verified current `main` HEAD.
- Android validation run [#51849837011](https://github.com/ArduinGlaber/lumos-app-lab/actions/runs/51849837011), attempt 2, passed all three jobs. The initial Binder/emulator-memory failure was transient; no reproducible product defect was established.
- MEmu remains **NOT VERIFIED**. A prepared harness or successful Android CI run is not evidence that MEmu itself was executed.
- PR #30 remains an open draft outside `main`; it is not part of the verified baseline.
