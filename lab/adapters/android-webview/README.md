# Android Python + WebView adapter (prototype)

This adapter keeps business logic and local persistence in Python, and renders the UI with bundled HTML/CSS/JavaScript. A minimal Java Activity is only the Android lifecycle/WebView bridge; it starts the embedded Python runtime through Chaquopy.

- Chaquopy 17.2.0, Python 3.12.
- Android Gradle Plugin 9.5.0, Gradle 9.6.0, JDK 17.
- minSdk 24; ABIs arm64-v8a and x86_64.
- Python HTTP server binds only to 127.0.0.1; SQLite database is stored in app-private files.
- Android creates a fresh 256-bit random session token for each Activity session. It passes the token directly to embedded Python and injects it into the trusted local WebView after page load. The token is not placed in a URL or logged. Release builds do not persist it.
- Every `/api/*` endpoint requires an exact Bearer token match using `hmac.compare_digest`. Static bundled web assets remain accessible to the WebView.

The API now rejects missing and incorrect tokens with HTTP 401. Automated Python tests cover unauthenticated GET/POST/PUT/DELETE, incorrect tokens, authenticated CRUD, and public static frontend delivery. The emulator smoke test independently verifies public UI delivery, HTTP 401 for missing/invalid credentials, and authenticated CRUD/search. Android instrumentation then drives the real WebView DOM and verifies create, search, update and delete through the JavaScript client, authenticated loopback API and SQLite. This browser-to-backend E2E test is complemented by Android instrumentation which recreates the Activity, proves a stale session token cannot stop the replacement server, and uses UI Automator to tap Save and Delete through Android's accessibility tree. The UI Automator check validates real device input dispatch and accessibility exposure for those controls; it does not constitute a full accessibility audit. For test access only, debug builds store the token in a private app-internal file readable by the CI harness through adb run-as; release builds never create that file.

The Android WebView adapter implements photo selection with the native Storage Access Framework document picker (`ACTION_OPEN_DOCUMENT`, multiple images) and photo capture with the system camera (`ACTION_IMAGE_CAPTURE`) through a non-exported AndroidX FileProvider. The camera output is written to an app-private cache URI, then downscaled in the WebView and uploaded to the loopback Python API using the per-Activity Bearer token. The capture flow relies on the camera app's own permission handling; Lumos does not request a broad camera or storage permission. Selected files are downscaled in the WebView and uploaded to the loopback Python API using the per-Activity Bearer token. The API accepts JPEG, PNG, and WebP payloads up to 5 MB each, stores opaque UUID-named files under the app-private files directory, and records metadata in SQLite. Photo reads and deletes are authenticated; deleting a note removes its photo metadata and files. No storage/media permission is requested because selection is user-mediated through the document picker. The generic starter does not expose a photo API. File selection, camera capture and private photo persistence remain Field Notes-specific capabilities and are not yet extracted as reusable domain-neutral modules.

Android UI Automator tests use the shared AndroidAccessibilityTestSupport helper. It resolves controls by Android accessibility class (for example, android.widget.Button) plus an exact accessible name, and requires exactly one match before tapping. Text-only selectors are intentionally avoided because static headings can expose overlapping text. This is a test-harness locator rule, not a claim that every generated app has passed a full accessibility audit.

This remains a prototype, not a production security certification. The Activity now invalidates its session token and stops the owned Python HTTP server on destruction; shutdown is idempotent, waits for the serving thread, and refuses stale Activity tokens after a newer session takes ownership. Automated tests cover token rotation, stale-owner protection, repeated shutdown and listener closure. Remaining work includes broader accessibility coverage, dependency/version locking, a stronger readiness probe, and physical-device tests. Do not store real sensitive data or release this build until those gates and a broader security review are complete. Do not treat an emulator launch smoke test as functional acceptance.

No JavaScript bridge is used. Navigation remains restricted to the app's loopback origin.

References: [Chaquopy Android integration](https://chaquo.com/chaquopy/doc/current/android.html) documents Python embedding, runtime startup and ABI filters. [Android WebView guide](https://developer.android.com/develop/ui/views/layout/webapps/webview) documents JavaScript configuration and WebView hosting. [Android WebView security guidance](https://developer.android.com/privacy-and-security/risks/insecure-webview-native-bridges) informs the no-JavaScript-bridge design and the rule to load only app-owned content.


## Domain-neutral runtime proof (implemented and tested)

The reusable transport/runtime boundary is being extracted into `runtime/loopback_host.py`. It owns:
- Binding the HTTP server only to `127.0.0.1`.
- Per-Activity 256-bit Bearer-token authentication for every `/api/*` route.
- Static web asset delivery with path containment checks and safe response headers.
- JSON request-size and parse validation.
- Dispatching API calls to an application-supplied handler, including binary responses.
- Token rotation and owner-checked shutdown.

The host deliberately knows nothing about notes, photos, contacts or campaigns. `lab/engine/generate_webview_starter.py` creates the Hello Lumos server and HTML/CSS/JS frontend from `lab/examples/hello-lumos.project.json`. A second job in the existing Android workflow builds the same Activity/Chaquopy/WebView host with this generated sample, then runs an emulator HTTP smoke test and a WebView instrumentation test. This is a focused runtime proof, not yet evidence that the full project generator can generate arbitrary app domains or that Field Notes has been migrated to the shared host.

Run the host contract tests with:

```bash
python3 -m unittest discover -s lab/adapters/android-webview/tests -p 'test_domain_neutral_host.py' -v
```


Latest CI evidence: run `51406353279` passed the six generic host contract tests, Android APK assembly, emulator HTTP smoke check, and `GenericWebViewSmokeTest` through `connectedDebugAndroidTest`. The emulator probe reported `PASS: independent Hello Lumos Android WebView + authenticated generic API`. The subsequent generator-based pipeline is now being validated in CI; instrumentation reports are retained as an artifact.


## Contract-driven generic starter adapter

The Hello Lumos sample is now generated from `lab/examples/hello-lumos.project.json` by `lab/engine/generate_webview_starter.py`. It is no longer a hand-maintained server/frontend copied into the workflow.

The adapter registry has two distinct Python/WebView entries:
- `python-webview` for the specialized `local-notes` domain and its SQLite/photo implementation.
- `python-webview-starter` for the `general-mobile` domain. It generates a domain-neutral project shell, authenticated loopback API, project metadata endpoint and web UI. It does not generate business workflows or domain persistence.

The Android workflow now generates Hello Lumos from its contract, copies the generated files into the Android host template, compiles the APK, and runs the same emulator HTTP and WebView instrumentation checks. This closes the gap between a hand-authored runtime demo and a contract-driven starter generation pipeline.


## Field Notes migration to the shared host

The Android Field Notes template now uses the same `runtime/loopback_host.py` transport as the generic starter. Its domain routes and SQLite/photo behavior live in `template/app/src/main/python/notes_api.py`; `server.py` is now a thin composition wrapper. Authentication, loopback binding, static asset containment, JSON limits and server lifecycle are no longer duplicated in the Android Notes server.

The existing authentication/CRUD/photo tests still exercise the compatibility `create_handler` entry point and the real `start_server` lifecycle. The generic starter and Field Notes therefore share transport but retain separate domain logic. The standalone desktop/web output from `generate_web_python.py` remains a separate specialized implementation and is the next remaining duplication to assess.


## Existing-project patch executor (limited)

Python/WebView adapters now declare `lab/engine/git_patch_executor.py` for a narrow safe modification stage. Given an existing local Git clone, base ref, new `lumos/*` branch, isolated worktree path and a reviewed unified diff, it checks/applies the patch and reports changed files plus SHA-256. It never commits, pushes, opens a PR or runs the destination repository's tests. Remote cloning and AI-generated change proposals are outside this executor.

Example:

```bash
python lab/engine/git_patch_executor.py \
  --repository /path/to/local/clone \
  --base-ref main \
  --branch lumos/reviewed-change \
  --worktree /tmp/lumos-worktrees/reviewed-change \
  --patch /path/to/reviewed.patch \
  --report-out /tmp/lumos-worktrees/reviewed-change-report.json
```

The Kotlin/Compose adapter remains planned and cannot use this executor until its own native adapter and verification pipeline are implemented.
