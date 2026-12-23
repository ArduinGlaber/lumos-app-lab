# Durable project registry — implementation slice

## Scope
`lab/engine/project_store.py` is a Python standard-library SQLite persistence service for Lumos project state. It is intentionally separate from generated application databases and from the Lab UI server.

## Stored state
- Stable project ID and name.
- Independent repository, branch and source commit.
- Contract version and selected adapter ID.
- Project status, current task and next action.
- Explicit approvals and known failures.
- Append-only project events.
- Test/build/artifact/device evidence with source commit, environment, toolchain, report reference and SHA-256 where available.

## Safety and consistency
- File-backed SQLite database; WAL mode, foreign keys and busy timeout.
- Optimistic revision checks prevent silent lost updates.
- Events and evidence are append-only through the public API.
- Unknown fields are rejected rather than silently persisted.
- Credential-like field names are rejected recursively; credentials must remain in a secret manager or environment, not project state.
- Evidence hashes and source commit identifiers are format-validated.

## Current limitations
- This module is not yet connected to `lab/ui/serve.py`; the UI remains fixture-driven and its `/api/*` routes still return 404.
- There is no GitHub checkout/edit/commit executor.
- There is no migration framework beyond the initial SQLite schema.
- Evidence references are metadata; this module does not download or verify external reports or artifacts.
- No multi-process stress or physical-device resume test has been performed yet.

## Acceptance
- Unit tests prove persistence across reopening the database.
- Unit tests prove revision conflict detection, event/evidence retrieval, SHA validation and credential-field rejection.
- The generic contract workflow must execute these tests before this service is treated as a reusable component.


## CI result
Run `51398597624` completed successfully. The generic contract workflow ran the learning catalog tests and all 20 Lab tests, including the five new ProjectStore tests. This validates the file-backed SQLite persistence service's tested operations; it does not establish UI integration or multi-process stress behavior.


## Contract registration
A CLI bridge now validates a project contract, resolves its adapter plan and registers the resulting project state:

```bash
python lab/engine/register_project.py path/to/project.project.json
```

Use `--database` or `LUMOS_PROJECT_DB` to select the SQLite file. The command records project identity, repository/branch where applicable, adapter, current task, next action, plan blockers and a `contract_registered` event. It does not generate source or modify repositories.
