# mobile-actions-governance-hardening

Objective: complete Phase 0+1 from the 2026-12-29 audit — mobile/GitHub Actions governance and immediate hardening — so the Android-first factory can be operated from a phone with poor connectivity.
Problem: governance names ChatGPT as the only operator, completion notifications flood issues, workflow path filters can miss the notify workflow, dependency/action versions are not fully pinned, and the notes generator has two concrete security edges.
Why: José's only terminal is a mobile phone; GitHub is the cloud repository/state and GitHub Actions is the build and verification engine.
Scope: governance documents, workflow notification/filters, reproducibility pins, a minimal lint gate, and notes-generator hardening with regression tests.
Constraints: no push, PR, merge or workflow dispatch without José's separate approval; no local-build requirement for José; preserve the independence rule and evidence separation; Field Notes remains a reference regression, not the product.

## Specs
S1. "Android de principio a fin." / "Mi conexión a la red es pésima y solo tengo un móvil, por eso uso GitHub actions para todo el proceso."
    Acceptance: governing documents state the mobile-as-control-terminal, GitHub-as-state and Actions-as-build-engine model, with an authorized conversational assistant as operator instead of a single named product.
S2. "Empieza la Fase 0+1: gobernanza móvil/Actions y bordes inmediatos"
    Acceptance: successful workflow runs no longer create notification issues; failures/cancellations still notify; changing the notify workflow triggers a workflow that exercises it.
S3. Phase 1 reproducibility from the audit: pin what the repository's own architecture document requires to be pinned.
    Acceptance: third-party actions are pinned by commit SHA, Python is fixed at 3.12 in Android jobs, Python dependencies install from an exact-version manifest, the Android template carries a Gradle wrapper, and a conservative lint gate runs in CI.
S4. Phase 1 notes-generator edges from the audit: escaped project name in generated HTML and no unauthenticated non-loopback serving.
    Acceptance: regression tests prove a hostile project name cannot inject markup and the generated server refuses a non-loopback APP_HOST.

## Tasks
- [x] T1 (S1) route: docs governance commit: 45d946a
- [x] T2 (S2) route: workflows notify/filters commit: 0a00f6b
- [x] T3 (S3) route: reproducibility pins commit: 0a00f6b
- [x] T4 (S4) route: notes generator hardening commit: 08bed4a
- [x] T5 (S1-S4) route: verification and closure commit: this commit

## Log
L1. "Podemos mejorar este producto. Actúa como analist/diseñador de software senior con más de 10 años de experiencia y hagamos de esto la fabrica de aplicaciones que quiero q sea"
L2. "Android de principio a fin. Debes entender y operar bajo está idea siempre. Mi conexión a la red es pésima y solo tengo un móvil, por eso uso GitHub actions para todo el proceso."
L3. "Empieza la Fase 0+1: gobernanza móvil/Actions y bordes inmediatos"
L4. Classification: substantial — the work cannot be resumed from the request plus git diff alone because it spans governance, workflows, dependency policy and generator security with separate approval gates for push/PR/dispatch.
L5. Verification (local, 2026-12-29): ruff clean; knowledge tests 5 OK; lab tests 106 OK (104 + 2 new regression tests, observed RED before the fix); adapter tests 20/21 with one failure in test_api_listener_rejects_connections_to_non_loopback_interface. The same test fails identically on unmodified main in this sandbox (its fake interface address 198.19.0.2 accepts connections through the environment network), so it is recorded as a pre-existing environment artifact, not a regression; GitHub Actions remains the authoritative Android verification.
L6. Pending José's separate approval: push of feat/mobile-actions-governance-hardening, pull request, workflow dispatch and closing the 33 historical notification issues. None were performed.
L7. Extension requested by José 2026-12-29: any connected assistant must find specific instructions in the repository, and a work-order JSON drafted on any assistant's web must be executable with no assistant present. Added docs/assistant-onboarding.md, docs/work-order.md, lab/engine/extract_work_order.py with tests, an issue form and .github/workflows/factory-work-order.yml (dispatch or owner/collaborator issue; validate -> generate starter -> arm64 APK -> evidence artifact). Caveat preserved: Actions executes deterministic generator families only.
L8. Push adaptation: the GitHub connector snapshot push cannot carry the binary gradle-wrapper.jar or the gradlew executable bit. The template therefore keeps only gradle/wrapper/gradle-wrapper.properties (pinned distribution + SHA-256) and CI generates the wrapper with the pinned Gradle 9.6.0 before invoking ./gradlew, which also fits the mobile/Actions model: no binary blobs in the repository.
