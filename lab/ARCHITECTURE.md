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

The UI is backed by the durable SQLite project registry through its loopback API (projects, activity, events and evidence). It has no AI provider, GitHub synchronization, identity or job queue; conversation and decisions happen with the authorized assistant. Do not present drafts as sent messages.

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

## Factory orchestrator and adapter SPI
`lab/engine/orchestrator.py` is the single gated executor: validate -> resolve adapter -> approval -> generate -> verify -> evidence manifest. `lab/engine/adapter_spi.py` binds every implemented registry adapter to a uniform `generate(contract_path, output_dir) -> report` callable; planned adapters resolve as honestly blocked. The work-order workflow and project creation both go through this core instead of importing concrete generators.

## Repository modification
`lab/engine/modification_orchestrator.py` composes inspection, approval, the isolated `lumos/*` worktree patch executor, the client's own tests and an evidence-bounded PR body. It never commits, pushes or merges; publication is a separate approved step, and the client default branch is never touched.

## Flutter adapter (Android + Web)
`lab/engine/generate_flutter.py` emits a Dart CRUD overlay from a contract data_model; `.github/workflows/lab-flutter.yml` scaffolds android+web with pinned Flutter 3.50.0, then analyzes, tests and builds APK + web on Linux. iOS/macOS are pending (macOS runner + Apple signing) and desktop is unverified.

## Kotlin native adapter (Android Compose)
`kotlin-native` (stack `kotlin-native`, android, domains `*`) is the deep-Android specialist: `lab/engine/generate_kotlin.py` emits a self-contained Gradle Kotlin DSL project (pinned AGP/Kotlin/Compose BOM, Compose MainActivity with entity CRUD, search and SharedPreferences persistence from the contract data_model, design-token theme with configurable dark mode, generated launcher icon). `.github/workflows/lab-kotlin.yml` generates the generic example, runs its unit tests and builds the arm64 release APK with minify/shrink as evidence. The older `kotlin-compose` registry entry remains planned, so contracts naming that stack stay honestly blocked. Release signing in generated projects is a debug-key placeholder, not production signing.

## Current generator boundary
Three generators exist: a domain-neutral Python/SQLite web CRUD generator driven by typed entities, a domain-neutral Android WebView starter scaffold, and a specialized local-notes generator retained as a reference regression. Each writes a generation report that defers any requirement without a matching capability and rejects unsupported targets instead of silently generating the wrong app. This is not yet a general-purpose natural-language app generator; current verified boundaries live in `docs/factory-capability-status.md`.

## Design identity (Phase 6A)
The optional contract `design` section (display_name, tagline, style,
palette seed/primary/background, color_mode, density, navigation, icon
motif/initials/colors) resolves in `lab/engine/design.py` to shared tokens
with deterministic defaults when absent, so old contracts keep working.
WebView starter, CRUD web, Android domain and Flutter all consume the same
tokens (CSS variables / Flutter colorSchemeSeed), and icons are rendered
deterministically with the standard library only: SVG + PNG, favicon/web
icons, Android adaptive icon resources with legacy mipmaps, and
`android:icon`/`roundIcon` in the template manifest. Workflows apply the
generated identity over the Android template / Flutter scaffold and run
`design.py check-apk-icon` on the built APK as scriptable identity
evidence. Screenshot/visual-diff evidence in the emulator remains pending
Actions; it is not claimed here.

## Factory panel (Phase 6B)
`panel/` is a lightweight installable static PWA for GitHub Pages, viewed
from the phone and addable to the home screen. `lab/engine/generate_panel.py`
builds `panel/panel.json` from public repository state only (example
contracts with their design identity, adapter registry, ODD phases); the
repository and Pages are public, so no tokens or private data ever enter
the panel, and actions link out to GitHub. `.github/workflows/panel-pages.yml`
regenerates and deploys it with minimal permissions once publishing is
approved and Pages is enabled.

## Runner queue

Each heavy workflow has its own FIFO lane (`lumos-queue-tests`,
`lumos-queue-android`, `lumos-queue-flutter`, `lumos-queue-kotlin`,
`lumos-queue-factory`,
`lumos-queue-panel`) with `queue: max`: GitHub keeps up to 100 runs pending
per lane and starts them one at a time in waiting order, while different
lanes run in parallel on separate runners. No run is cancelled by a newer
push and no extra branch or patch is needed to enqueue work. The lightweight
completion notifier stays outside the lanes so it can report finished runs.

## Flutter quote adapter

`flutter-quote` (stack flutter) generates offline quote apps from a contract `quote_model`: editable activity categories with seed prices, suppliers with CSV catalogs (import by paste, export via share), room-by-room labor, materials compared across suppliers, tax/totals and a shareable PDF report. Example: `lab/examples/quote-demo.project.json`.
