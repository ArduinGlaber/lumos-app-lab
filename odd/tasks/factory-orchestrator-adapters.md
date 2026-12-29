# factory-orchestrator-adapters

Objective: Phase 2 — a factory core orchestrator with executable adapter contracts, so orchestration lives in code instead of documents an assistant must remember.
Problem: the adapter registry is descriptive; project creation hardcodes adapter IDs and imports concrete generators, and no single executor enforces validation, approval, generation, verification and evidence gates in order.
Why: José operates from a mobile phone with poor connectivity; GitHub is durable state and Actions is the build engine. Any assistant — or no assistant, via a work order — must get the same gated behavior.
Scope: adapter SPI over the existing registry, orchestrator state machine with approval gate and evidence manifest, integration into the work-order workflow and project creation, tests and docs.
Constraints: no push/PR/merge/dispatch without José's separate approval; preserve honest blocked states for planned adapters; Android end-to-end remains the priority; generated evidence must separate generation, verification and platform build layers.

## Specs
S1. "Empieza la Fase 2: núcleo orquestador y adaptadores ejecutables"
    Acceptance: every implemented adapter in the registry resolves to an executable generator through one SPI; planned adapters resolve to an honest blocked result, never a fake generation.
S2. Orchestration gates are enforced by code: validate -> resolve adapter -> approval -> generate -> verify -> evidence.
    Acceptance: without explicit approval nothing is generated; each stage outcome is recorded in an evidence manifest with file hashes and the next action.
S3. The work-order workflow runs through the orchestrator.
    Acceptance: factory-work-order.yml invokes the orchestrator CLI; owner-submitted orders count as the approval, stated explicitly in the workflow.

## Tasks
- [ ] T1 (S1) route: adapter SPI commit: pending
- [ ] T2 (S2) route: orchestrator commit: pending
- [ ] T3 (S3) route: workflow + project_creation integration commit: pending
- [ ] T4 (S1-S3) route: verification and closure commit: pending

## Log
L1. "Empieza la Fase 2: núcleo orquestador y adaptadores ejecutables"
L2. Classification: substantial — new core modules, gate semantics and workflow integration cannot be resumed from the request plus git diff alone.
