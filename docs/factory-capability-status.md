# Factory capability status

This document describes what the current code can execute, not the long-term mission.

| Capability | Implemented and verifiable now | Explicit boundary |
|---|---|---|
| Create | Contract validation; adapter resolution; domain-neutral Python/SQLite web CRUD generation from typed entities and fields; SQLite persistence; browser UI; local project versioning and registry/evidence records. | The CRUD adapter does not infer arbitrary complex workflows, relational business rules, authentication, multi-user authorization or production deployment. Android WebView remains a starter scaffold; Kotlin/Compose and other unimplemented adapters are blocked. |
| Modify | Read-only source inventory; common stack markers; file hashes; Git revision/dirty-state capture; isolated local worktree creation; reviewed unified-diff application; stale-base and publication-manifest validation; ChatGPT GitHub handoff for branch/file/PR operations. | The local patch executor does not generate a patch, run untrusted project code, commit or push. Remote writes are performed by ChatGPT through the authorized GitHub connection. Client build/tests are only verified when that repository's own Actions actually run. |
| Recover | APK structure/hash inventory; safe extraction of packaged assets, resources, DEX and native components; zip-slip/symlink/size guards; optional explicitly requested JADX decompilation and Apktool resource decoding/rebuild attempt; recovery report and per-file hashes. | Decompiled output is not original source. DEX/native code cannot be reliably restored to original source. Binary resource decoding depends on external tools. An Apktool rebuild is a repackaged APK, not restoration of the original source project; broader project reconstruction still requires analysis, dependency/build reconstruction and validation. |

## Evidence rules

- A passing Lumos Lab CI run validates the Lab code and its tests, not an arbitrary client application.
- A generated CRUD app is validated by generated-code tests and HTTP CRUD integration tests; this does not prove production readiness.
- A local patch-application result is not a remote commit or PR.
- A GitHub file write is not a client build/test.
- APK extraction or decompilation is not proof of a reproducible, buildable recovered application.
- No default branch is changed and no PR is merged by the Lab workflow without explicit authorization.
