# repo-modification-orchestration

Objective: Phase 4 (local first) — one gated executor for modifying an existing repository: inspect -> approval -> isolated worktree patch -> run the project's own tests -> evidence + PR body.
Problem: inspection, patch execution and GitHub handoff exist as separate modules; nothing composes them, runs the client tests, or refuses stale/dirty/unapproved changes in one place.
Why: José's factory must modify existing apps without ever touching their default branch, and evidence must separate patch application, test execution and publication.
Scope: modification orchestrator module + CLI, tests against a real local client repository, docs. No commit, push, PR or merge is performed by the orchestrator.
Constraints: local only until José approves upload; test commands are explicit argument lists supplied by the caller, never shell strings from a contract; timeouts bounded; dirty or stale bases blocked.

## Specs
S1. "Sigue en local con la Fase 4: modificación de repos existentes"
    Acceptance: implemented and verified locally; nothing pushed.
S2. Gates enforced by code: clean base at exact commit, explicit approval, lumos/* worktree branch, patch check, client tests, evidence manifest.
    Acceptance: unapproved/dirty/stale inputs are blocked before any patch; a failing client test suite yields a failed status with the worktree preserved for inspection.
S3. Publication remains a separate approved step.
    Acceptance: output includes a ready PR body and diff; committed/pushed/merged are always false in the manifest.

## Tasks
- [x] T1 (S2) route: modification orchestrator commit: pending
- [x] T2 (S1-S3) route: tests, docs, verification commit: pending

## Log
L1. "Sigue en local con la Fase 4: modificación de repos existentes"
L2. Classification: substantial — new gated composition over inspection/patch/handoff.
L3. Verification (local, 2026-12-29): real client-repo tests — approved change passes client unittest in isolated worktree with default branch untouched; unapproved and dirty inputs blocked before patching; failing client tests fail the run with worktree preserved. Ruff clean; lab tests 124 OK. Nothing pushed.
