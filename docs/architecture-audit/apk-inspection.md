# APK inspection and recovery assessment — Field Notes reference APK

## Sample and provenance
- Source workflow: PR #14 Android run `51400610211`.
- Artifact ID: `17692345550` (`lumos-field-notes-android-reference`).
- APK file: `lumos-field-notes-reference-debug.apk`.
- File size: 41,223,790 bytes.
- SHA-256: `b2ccbd84af65d3c390111a1badb0e4d4a9f1099f783eff3890e1d6206ae71129`.
- The artifact's `SHA256SUMS.txt` contains the same digest.

## Structural findings
- ZIP integrity passed; 154 top-level entries.
- Android binary manifest and `resources.arsc` are present.
- Four DEX files are present.
- Native library ABIs: `arm64-v8a` and `x86_64`.
- The APK contains Chaquopy assets, CPython 3.12 native runtime, SQLite and OpenSSL native libraries.
- Nested `assets/chaquopy/app.imy` is itself a ZIP archive. It contains `server.pyc` and the web assets `web/app.js`, `web/index.html`, and `web/style.css`.

## Recovery assessment
- HTML, CSS and JavaScript assets are directly recoverable from the nested archive.
- The Python server is present as `.pyc` bytecode, not as the original `.py` source.
- Android code is present as DEX bytecode, not as the original Android Studio/Kotlin/Java source project.
- Native runtime libraries and resources are present, but their presence does not recreate Gradle files, dependency locks, signing keys, original build settings or repository history.
- The manifest is binary. This audit container did not have `aapt`, `apkanalyzer` or `apksigner`, so package ID, SDK levels, permissions and certificate/signature details remain unverified.
- No claim is made that the original source can be recovered exactly.

## Reusable inspector
`lab/engine/inspect_apk.py` performs a standard-library structural inspection, reports hashes, DEX/ABI/native/resource/asset inventory, inspects nested Chaquopy app payloads, and invokes Android SDK inspection tools when installed. It does not decompile or extract application code automatically.

Run:

```bash
python lab/engine/inspect_apk.py path/to/application.apk --out apk-report.json
```

The inspector deliberately reports missing tooling and recovery limits rather than guessing manifest or signature data.
