# Android Python + WebView adapter (prototype)

This adapter keeps business logic and local persistence in Python, and renders the UI with bundled HTML/CSS/JavaScript. A minimal Java Activity is only the Android lifecycle/WebView bridge; it starts the embedded Python runtime through Chaquopy.

- Chaquopy 17.2.0, Python 3.12.
- Android Gradle Plugin 9.5.0, Gradle 9.6.0, JDK 17.
- minSdk 24; ABIs arm64-v8a and x86_64.
- Python HTTP server binds only to 127.0.0.1; SQLite database is stored in app-private files.

The current template is a prototype. The loopback API has no authentication yet: do not store real sensitive data or release this build. Before production use, add an authenticated/private IPC channel, lifecycle shutdown/restart handling, a stronger readiness probe, Android UI instrumentation, accessibility checks, dependency/version locking and physical-device tests. Do not treat an emulator launch smoke test as functional acceptance.

References: [Chaquopy Android integration](https://chaquo.com/chaquopy/doc/current/android.html) documents Python embedding, runtime startup and ABI filters. [Android WebView guide](https://developer.android.com/develop/ui/views/layout/webapps/webview) documents JavaScript configuration and WebView hosting. [Android WebView security guidance](https://developer.android.com/privacy-and-security/risks/insecure-webview-native-bridges) informs the no-JavaScript-bridge design and the rule to load only app-owned content.
