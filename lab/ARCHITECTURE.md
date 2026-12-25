# Laboratory architecture

## Separation of concerns
1. **Brief intake:** translate plain-language intent into a project contract; ask only about product decisions that materially affect behavior, privacy or delivery.
2. **Contract validation:** reject incomplete, contradictory or unsafe specifications.
3. **Planning:** select platform, UI, language, adapters, dependencies, tests and acceptance criteria.
4. **Generation adapter:** create maintainable source from templates and approved requirements.
5. **Build adapter:** install pinned toolchains and produce reproducible artifacts.
6. **Quality adapter:** run unit/integration tests, static analysis, UI tests, emulator tests and physical-device validation proportionally.
7. **Evidence and delivery:** publish source branch/PR, artifact, SHA-256, test report and known limitations.

## Priority 1: natural-language application creation
`brief → project contract → plan → generated source → build → tests → emulator → installable artifact + evidence`

Python is the default logic language. HTML5/CSS3/JavaScript is the preferred interface layer. The first generator emits a runnable Python standard-library HTTP server plus bundled web assets. This proves brief-to-source generation and local behavior; it does **not** yet produce an Android APK.

## Lumos App Lab product interface
The product UI is maintained separately under `lab/ui/`; it is not the frontend generated for user applications and is not part of the Android notes template. It is a mobile-first, chat-centred web shell with Chat, Projects and Activity destinations, served locally by a Python standard-library HTTP server. The initial slice includes navigation, filters, project summaries, expandable activity details and session-only drafts.

The current UI deliberately uses fixture data and has no AI provider, persistent project registry, activity service, GitHub synchronization, identity or job queue. The API boundary returns 404 until real services are designed and implemented. The integration plan is documented in `docs/lab-ui-integration.md`. Do not present fixtures as live project records or drafts as sent messages.

## Priority 2: existing project modification
Reuse planning, build, test, provenance and delivery services. Add repository inspection, dependency discovery, architecture mapping, change-impact analysis, isolated branch creation and regression preservation. Never overwrite the source project or push directly to its protected default branch.

## Priority 3: APK recovery
Identify package metadata, SDK/ABI, frameworks, resources, manifest, native libraries, assets and bytecode. Recover source selectively where possible, label decompiler output as reconstructed rather than original, and record irrecoverable information. Exclude sensitive assets before publishing artifacts.

## Technology adapters
- **Python + HTML/CSS/JS:** default for maintainable cross-platform logic and familiar UI authoring.
- **Python + Android WebView:** intended Android route for bundled web UI and Python logic; still requires a dedicated, tested packaging/bridge adapter.
- **Python/Kivy:** alternative when a native Python-rendered UI is more appropriate.
- **BeeWare:** optional candidate subject to compatibility testing.
- **Kotlin/Java and Flutter:** specialist alternatives, never assumed defaults.

Adapter choice must be based on offline behavior, performance, platform APIs, maintainability and packaging maturity. Do not promise Android support merely because a desktop/web scaffold runs.

## Project contract
The v1 JSON contract is `lab/PROJECT_SPEC.schema.json`. JSON is the canonical interchange format for model output, CI, generators and future clients.

## Security and provenance
- No production signing secrets in CI; use ephemeral test signing until a separately approved release process exists.
- No real customer records in source, fixtures, logs, screenshots or public artifacts.
- Pin action versions, toolchains and dependencies before claiming reproducibility.
- Record commit SHA, build environment, dependency lock state, artifact SHA-256 and test outcomes.
- Separate build, test, artifact publication, integration and production release permissions.

## Android Python/WebView prototype
A prototype adapter is present under `lab/adapters/android-webview`. Chaquopy embeds the Python runtime; a small Java Activity starts a loopback-only Python HTTP service, while the WebView renders bundled HTML/CSS/JS. The prototype targets minSdk 24 and arm64-v8a/x86_64. This is a deliberate thin Android bridge, not a switch to Java/Kotlin application logic. Build, emulator, lifecycle, security and physical-device tests are still required before production use.

## Current generator boundary
The first generator is intentionally scoped to local note-taking briefs. It emits CRUD/search/SQLite behavior and a bundled web UI, and writes a generation report that explicitly defers photo/media features and any requirement without a matching capability. It rejects unrelated application domains instead of silently generating the wrong app. This is a tested vertical slice, not yet a general-purpose natural-language app generator.
