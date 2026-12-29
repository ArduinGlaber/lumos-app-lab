# flutter-adapter

Objective: Phase 5 (local first) — second factory stack with Flutter, Android + Web first, iOS declared pending.
Problem: the only implemented stacks are Python/WebView and Python web; kotlin-compose is planned and Android-only, so the factory cannot prove stack independence or multiplatform delivery from one contract.
Why: José chose Flutter over Kotlin for Phase 5 because it is more multiplatform; Android remains the first deliverable and Web comes from the same Dart code, both verifiable on Linux Actions runners under his mobile-only model.
Scope: flutter adapter + generator emitting a Dart CRUD app overlay (pubspec, lib, widget test) from a contract data_model, registry/SPI integration, inventory example, Actions workflow that scaffolds android+web, analyzes, tests and builds APK + web. Kotlin/Compose stays planned for deep-Android work.
Constraints: local only until José approves upload; iOS/macOS require macOS runners and Apple signing and are declared not implemented, never implied; desktop unverified; dependencies exact-pinned; no vendored Flutter scaffold (Actions generates it with the pinned SDK).

## Specs
S1. "Fase 5 con Flutter: Android + Web primero, iOS declarado pendiente"
    Acceptance: implemented and verified locally as far as this environment allows (no Flutter SDK here; Dart compile evidence is an Actions layer after upload, declared as such).
S2. One contract, one Dart codebase, Android + Web.
    Acceptance: generator output is platform-neutral Dart; workflow builds both targets from it on Linux.
S3. Honest boundaries.
    Acceptance: report/registry declare iOS pending (macOS runner + signing), desktop unverified, relationships beyond CRUD not implemented.

## Tasks
- [x] T1 (S2) route: Flutter generator commit: pending
- [x] T2 (S1-S3) route: registry/SPI/example/workflow/tests commit: pending

## Log
L1. "Fase 5 con Flutter: Android + Web primero, iOS declarado pendiente"
L2. Classification: substantial — new stack, generator, CI pipeline and contract surface.
L3. Flutter 3.50.0 and subosito/flutter-action v2.21.0 verified by git ls-remote on 2026-12-29; shared_preferences 2.5.6 verified on pub.dev.
L4. Verification (local, 2026-12-29): orchestrator resolves flutter and generates the inventory overlay; YAML valid; ruff clean; lab tests 126 OK. No Flutter/Dart SDK in this environment, so flutter analyze/test/build evidence is pending the Actions run after upload — declared, not claimed.
