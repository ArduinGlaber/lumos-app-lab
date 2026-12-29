# Lumos App Lab

Lumos App Lab is an independent application factory operated through an authorized conversational assistant. See the repository mission charter, [conversational creation protocol](../docs/conversational-creation-protocol.md) and assistant/GitHub operations protocol for governing architecture and project handoff.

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

## Live corrections and resumable project work

The `project_change_flow.py` module builds on the existing append-only `ProjectStore` event log:

- `initialize_project_revisions` stores the initial reviewed specification and plan snapshots as revision 1.
- `request_project_change` records a proposed correction and its impact without changing the active revisions.
- `resolve_project_change` activates new specification/plan revisions only when the decision is `approved`; rejected or changes-requested proposals do not activate.
- `revise_project_change` resubmits a proposal after changes are requested.
- `begin_project_task` captures the active revision context; `require_current_task_context` and `complete_project_task` reject work made stale by an approved change affecting that task.
- `resume_project_work` reconstructs active revisions, pending changes, task state, events and evidence after reopening the store.

Impact declarations must list affected task IDs, or use `["*"]` when the change affects all tasks. The controller pauses new task starts while a change is pending and does not automatically wrap generators or external tools; callers must invoke its gates. Project snapshots inherit the store's rejection of credential-like fields and must not contain secrets.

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

The bundle contains `recovery-report.json`, a README, extracted files and SHA-256 hashes. The inspector decodes selected binary-manifest metadata (package, SDK levels, requested/declared permissions and selected application flags); it does not reconstruct the complete manifest XML or decode the compiled resource table. Packaged assets may include source-like HTML/JavaScript or other files, but DEX is compiled bytecode. This workflow does not claim to recover original source or reconstruct a buildable application when the APK does not contain the required source/build metadata.


See [Block 3 capability verification](../docs/block-3-verification.md) for the end-to-end creation/modification tests and a real APK inspection report.
