# Lumos App Lab

Lumos App Lab is an independent application factory operated through ChatGPT. See the repository mission charter, [conversational creation protocol](../docs/conversational-creation-protocol.md) and ChatGPT/GitHub operations protocol for governing architecture and project handoff.

## Generic Python/SQLite web applications

The `python-web-crud` adapter generates a local browser application from a project contract with `target.platform = "web"` and a `data_model.entities` collection. Each entity defines typed fields; the generated application provides create, list/read, update, delete, text search and SQLite persistence.

Example contract: `examples/inventory-catalog-web.project.json`.

Generate source:

```sh
python3 lab/engine/validate_project.py lab/examples/inventory-catalog-web.project.json --plan-out /tmp/lumos-plan.json
python3 lab/engine/generate_data_web.py lab/examples/inventory-catalog-web.project.json --out /tmp/inventory-catalog
python3 /tmp/inventory-catalog/server.py
```

Open `http://127.0.0.1:8000` in a browser. The generated server binds only to loopback. This adapter is a local single-operator CRUD foundation, not a production deployment: authentication, multi-user authorization, TLS, backup/migration policy, relational workflows and production hardening are not included. The generated report lists these limits.

## APK inspection and recovery bundle

Inspect an APK without executing its contents:

```sh
python3 lab/engine/apk_recovery.py path/to/application.apk
```

Extract packaged assets, resources, DEX and native components to a new or empty directory:

```sh
python3 lab/engine/apk_recovery.py path/to/application.apk --out /tmp/recovered-application
```

If JADX and/or Apktool are already installed and you explicitly want to invoke those external parsers:

```sh
python3 lab/engine/apk_recovery.py path/to/application.apk --out /tmp/recovered-application --jadx --apktool
```

The tools run with a sanitized HOME, without a shell, with output discarded and a 5-minute timeout. They are optional; unavailable or failed tools are reported in the recovery report. Review APKs as untrusted input and run this workflow in an isolated environment.

The bundle contains `recovery-report.json`, a README, extracted files and SHA-256 hashes. Packaged assets may include source-like HTML/JavaScript or other files, but DEX is compiled bytecode. This workflow does not claim to recover original source or reconstruct a buildable application when the APK does not contain the required source/build metadata.
