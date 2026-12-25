# Android Python + WebView adapter (prototype)

This adapter keeps business logic and local persistence in Python, and renders the UI with bundled HTML/CSS/JavaScript. A minimal Java Activity is only the Android lifecycle/WebView bridge; it starts the embedded Python runtime through Chaquopy.

- Chaquopy 17.2.0, Python 3.12.
- Android Gradle Plugin 9.5.0, Gradle 9.6.0, JDK 17.
- minSdk 24; ABIs arm64-v8a and x86_64.
- Python HTTP server binds only to 127.0.0.1; SQLite database is stored in app-private files.
- Android creates a fresh 256-bit random session token for each Activity session. It passes the token directly to embedded Python and injects it into the trusted local WebView after page load. The token is not placed in a URL or logged. Release builds do not persist it.
- Every `/api/*` endpoint requires an exact Bearer token match using `hmac.compare_digest`. Static bundled web assets remain accessible to the WebView.

The API now rejects missing and incorrect tokens with HTTP 401. Automated Python tests cover unauthenticated GET/POST/PUT/DELETE, incorrect tokens, authenticated CRUD, and public static frontend delivery. The emulator smoke test independently verifies public UI delivery, HTTP 401 for missing/invalid credentials, and authenticated CRUD/search. Android instrumentation then drives the real WebView DOM and verifies create, search, update and delete through the JavaScript client, authenticated loopback API and SQLite. This browser-to-backend E2E test is complemented by Android instrumentation which recreates the Activity, proves a stale session token cannot stop the replacement server, and uses UI Automator to tap Save and Delete through Android's accessibility tree. The UI Automator check validates real device input dispatch and accessibility exposure for those controls; it does not constitute a full accessibility audit. For test access only, debug builds store the token in a private app-internal file readable by the CI harness through adb run-as; release builds never create that file.

Android UI Automator tests use the shared AndroidAccessibilityTestSupport helper. It resolves controls by Android accessibility class (for example, android.widget.Button) plus an exact accessible name, and requires exactly one match before tapping. Text-only selectors are intentionally avoided because static headings can expose overlapping text. This is a test-harness locator rule, not a claim that every generated app has passed a full accessibility audit.

This remains a prototype, not a production security certification. The Activity now invalidates its session token and stops the owned Python HTTP server on destruction; shutdown is idempotent, waits for the serving thread, and refuses stale Activity tokens after a newer session takes ownership. Automated tests cover token rotation, stale-owner protection, repeated shutdown and listener closure. Remaining work includes broader accessibility coverage, dependency/version locking, a stronger readiness probe, and physical-device tests. Do not store real sensitive data or release this build until those gates and a broader security review are complete. Do not treat an emulator launch smoke test as functional acceptance.

No JavaScript bridge is used. Navigation remains restricted to the app's loopback origin.

References: [Chaquopy Android integration](https://chaquo.com/chaquopy/doc/current/android.html) documents Python embedding, runtime startup and ABI filters. [Android WebView guide](https://developer.android.com/develop/ui/views/layout/webapps/webview) documents JavaScript configuration and WebView hosting. [Android WebView security guidance](https://developer.android.com/privacy-and-security/risks/insecure-webview-native-bridges) informs the no-JavaScript-bridge design and the rule to load only app-owned content.
