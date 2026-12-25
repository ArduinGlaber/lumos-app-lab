# Existing-project modification plan boundary

## Contract
The project contract now supports `brief.mode = "modify"`. Such a contract must include:
- repository identifier (`owner/repository`);
- base ref;
- optional isolated working branch.

## Adapter routing
The modification planner resolves the same explicit adapter registry used by create-mode planning. It checks platform, stack, domain, frontend/backend and implementation status before proposing any work.

- Implemented adapter: the engine may emit a reviewable modification plan with repository inspection, dependency/architecture mapping, impact analysis, test preservation and validation delegation stages.
- Planned or unsupported adapter: the plan is blocked before any generator is selected. Kotlin/Compose remains blocked because its Lumos adapter has no executable generator/build pipeline.

## Execution boundary
This is still a plan, not a modification engine:
- `execution_ready` is always false.
- No repository is cloned or checked out.
- No file is edited or committed.
- No branch is pushed.
- No repository-native tests/builds are executed by Lumos.

The plan explicitly records this blocker. A later executor must use an isolated branch, inspect existing tests first, produce a reviewable diff, run target-repository checks and attach commit/build/test evidence before it can be considered end-to-end.

## Regression tests
- Modify mode without source metadata is rejected by the project schema.
- Field Notes resolves to its registered Python/WebView adapter but remains plan-only.
- Kotlin/Compose resolves to its planned adapter and is blocked without ever scheduling the Python notes generator.
