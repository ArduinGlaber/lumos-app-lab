# kotlin-native-adapter

Objective: generic native Kotlin/Jetpack Compose Android adapter, local only
(no push), so the factory can generate a deep-Android app from a contract
without WebView/Python or Flutter.
Problem: `kotlin-compose` is registered `planned` with no generator; contracts
asking for native Kotlin are honestly blocked today.
Scope: `kotlin-native` adapter (android, domains `*`) in the registry, stack
value in the contract schema, `lab/engine/generate_kotlin.py` emitting a
minimal compilable Gradle Kotlin DSL project (pinned AGP/Kotlin/Compose,
Compose MainActivity with contract design tokens incl. dark mode, generated
icon assets, README, generation-report), SPI/orchestrator integration, a
generic example contract, FIFO CI workflow building the example arm64 release
(minify/shrink) with evidence, and generator tests. No client data (CL-041);
small APK rules apply (arm64 only, minify/shrink, no heavy dependencies).
Constraints: local branch/commit only; push/PR/merge need separate approval.
`kotlin-compose` stays planned (its blocked-contract semantics are unchanged);
release signing in the generated project is the debug key placeholder, not
production signing. Compile evidence is the Actions layer after upload;
locally only generator/unit evidence is claimed.

## Specs
S1. Registry declares `kotlin-native` implemented (android, `*`) bound in the
    adapter SPI; orchestrator resolves and generates from a contract.
S2. Generated project is a self-contained Android Kotlin/Compose app:
    settings/root/app Gradle Kotlin DSL with pinned versions, manifest,
    Compose UI (entity CRUD + search + local persistence from data_model,
    generic fallback entity without one), design-token theme (dark
    configurable), icon assets, README, generation-report.
S3. CI workflow `lab-kotlin.yml` uses FIFO lane `lumos-queue-kotlin`
    (`queue: max`, no cancellation), builds the generic example arm64 release
    with minify/shrink and uploads APK + report + icon evidence.
S4. Honest boundaries: Android only, no production signing, relationships /
    workflows beyond entity CRUD not implemented, emulator/device acceptance
    is a separate evidence layer.

## Tasks
- [x] T1 (S1,S2) generator + schema stack + registry/SPI + example
- [x] T2 (S3,S4) CI workflow + tests + panel regeneration + verification

## Log
L1. Classification: substantial — new stack, generator, CI pipeline and
    contract surface; tracked here before the first write.
L2. Versions pinned to a mutually compatible set (AGP 8.7.3, Kotlin 2.0.21
    incl. Compose compiler plugin, Compose BOM 2024.12.01, Gradle 8.9,
    compile/target SDK 35, JDK 17); wrapper scripts are generated in CI from
    the pinned Gradle, following the android-webview workflow pattern.
L3. Verification (local): orchestrator resolves `kotlin-native` and generates
    the example with evidence manifest; lab tests 148 OK (incl. 7 new Kotlin
    generator tests), knowledge tests 5 OK, ruff check lab clean, workflow
    YAML valid. No Java/Gradle in this environment, so Kotlin compile, unit
    tests of the generated app and the arm64 APK are pending the Actions run
    after upload — declared, not claimed.
