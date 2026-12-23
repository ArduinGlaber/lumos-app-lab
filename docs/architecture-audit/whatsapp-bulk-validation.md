# WhatsApp Bulk — independence and adapter contract validation

## Scope and isolation
Repository inspected: `ArduinGlaber/WhatsApp-bulk-imagen-`.
This work adds only a Lumos project-contract fixture and tests in `lumos-app-lab`. No WhatsApp Bulk source, workflow, branch or release was modified.

## Observed implementation state

| Area | Repository evidence | Assessment |
|---|---|---|
| Android stack | Kotlin, Jetpack Compose, AndroidX Activity Compose, Material 3 | Implemented foundation |
| Platform target | minSdk 30, targetSdk 35, compileSdk 36, JDK 17 | Declared build configuration |
| Build | Gradle 8.11.1, Android SDK 36; Actions runs unit tests, lint and assembleDebug | Build pipeline exists |
| UI | Static Compose home screen with Campaigns, Destinations and Queue cards | UI skeleton only |
| Primary action | “Preparar primera campaña” has an empty click handler | No campaign flow yet |
| Persistence | README and DATABASE.md describe Room/SQLite as planned | Not implemented; Room is not a dependency in app/build.gradle.kts |
| Domain behavior | Campaigns, typed destinations and queue are documented as planned modules/entities | No repository/use-case implementation observed |
| Tests | One unit test checks the initial version constant | No behavior, Room, instrumented UI or device tests observed |
| WhatsApp integration | Documentation explicitly treats routes as experimental and avoids private databases/root/anti-spam evasion | Appropriate boundary; no actual send route implemented |

This is a legitimate independent Kotlin/Compose project, but its current state is a foundation skeleton, not a working bulk-messaging application. Lumos must preserve that distinction when registering or resuming it.

## Lumos contract fixture
`lab/examples/whatsapp-bulk.project.json` describes the independent project without importing its source code. It explicitly requests:
- Android + Kotlin/Compose + native frontend.
- A messaging domain and no Python backend.
- Consent gates, persistent queue state, pause/stop behavior, and safe handling of unknown outcomes.
- Personal data excluded from CI and production release disabled.

The registration regression now asserts that this contract resolves to the planned `kotlin-compose` adapter and is blocked with a clear missing-generator/pipeline reason. It must not fall back to the Field Notes Python generator.

## Capability conclusion
- Lumos can validate and register this project contract and preserve its selected stack.
- Lumos cannot yet generate or modify the Kotlin/Compose application.
- The external repository has its own Gradle build and should keep its own workflows, dependency graph, tests, secrets and release artifacts.
- A future Kotlin adapter should consume the same project lifecycle/evidence contracts while delegating build/test execution to the target repository's toolchain.

## Acceptance for a real Kotlin adapter
1. Generate or modify a minimal Kotlin/Compose project in an isolated branch.
2. Preserve the repository's existing Gradle settings and dependency versions.
3. Run unit tests, lint and APK assembly through its own workflow.
4. Add instrumentation tests before claiming UI behavior.
5. Record source commit, toolchain, workflow run, test report and APK SHA-256 in Lumos evidence.
6. Never route a Kotlin/Compose contract through `generate_web_python.py`.
