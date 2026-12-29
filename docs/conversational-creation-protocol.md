# Conversational application creation protocol

## Purpose

This protocol defines how the authorized assistant turns a user's natural-language description into a reviewable Lumos project specification. The conversation takes place with the authorized assistant itself. This is not a separate chat UI, an embedded model, or an external AI-provider integration.

The user may describe the application in a single message or over many conversational turns, including by voice transcription. The assistant is responsible for consolidating those turns into one coherent brief.

## Intake sequence

1. **Capture the goal.** Restate the problem the application should solve and identify its intended users and operating context when those facts affect behavior.
2. **Discover behavior.** Identify the main workflows, records, relationships, inputs, outputs, permissions and important edge cases. Do not assume that a generic CRUD screen is sufficient merely because it is the currently supported generator.
3. **Clarify essential decisions.** Ask only questions whose answers materially change product behavior, data/privacy, target platform or delivery. Ask one essential question at a time. Use a reasonable, clearly labeled assumption for non-critical details.
4. **Classify scope.** Separate confirmed requirements, assumptions, unresolved questions, deferred requirements and unsupported capabilities. Never present an assumption as a user-confirmed requirement.
5. **Choose a target deliberately.** Establish platform, application type and technology preferences from the user's needs. Explain when a requested target has no implemented adapter; do not silently substitute an unrelated stack.
6. **Define data and acceptance.** Where applicable, describe entities and typed fields. Write observable acceptance criteria for the important user workflows, not merely implementation tasks.
7. **Review privacy and delivery.** Record the data classification, whether real data may appear in CI (always false), required artifacts and any release/deployment boundary.
8. **Check feasibility.** Compare every requirement with the actual adapter capability registry and current factory capability status. Mark unsupported or unverified work explicitly.

## Reviewable brief

Before generation, present a concise human-readable specification containing:

- Application name and purpose.
- Intended users and operating context.
- Main workflows and functional requirements, prioritized.
- Data model and relationships, when relevant.
- Target platform and proposed stack, with the reason for the choice.
- Privacy/security expectations.
- Acceptance criteria.
- Assumptions and deferred scope.
- Unresolved questions.
- Unsupported requirements and their consequences.
- A staged implementation and verification outline.

The canonical machine-readable representation is lab/PROJECT_SPEC.schema.json. Populate brief.assumptions and brief.open_questions honestly. Do not invent a complete specification by filling material gaps with guesses.

## Approval and generation boundary

A specification is ready for generation only when:

- It passes the project contract schema and semantic validation.
- brief.open_questions is absent or empty.
- Unsupported requirements and deferred scope have been disclosed.
- The user has explicitly approved the presented specification and asked to create the application.

A request to discuss, explore, estimate, draft or revise an application is not approval to generate it. The creation engine independently rejects any contract containing unresolved brief.open_questions; this is a safety gate, not a replacement for conversational approval.

## Staged approvals during project work

The reviewed brief and the user's approval to create it are handled by the intake boundary above. Once a project is registered, subsequent work uses these ordered checkpoints:

1. **Implementation plan** — present the proposed work breakdown, affected components, dependencies, risks and verification plan.
2. **Implementation** — present the bounded implementation slice and its expected behavior before making that slice's changes.
3. **Verification** — present the test/build/device checks to be run and their scope before treating the result as accepted.
4. **Delivery** — present the resulting artifacts, evidence, known limitations and handoff before considering the work complete.

For each checkpoint, the assistant must:
- State the checkpoint's goal, exact deliverable, assumptions/dependencies and known blockers.
- Stop and wait for an explicit user decision before beginning the next checkpoint or its state-changing work.
- Treat **approved**, **rejected** and **changes requested** as distinct outcomes. Rejection or requested changes never unlock the next checkpoint.
- After a material correction, revise and re-present the affected deliverable; do not silently continue using the old version.
- Report what changed, what remained untouched, and what evidence was actually produced.

The reusable controller is `lab/engine/approval_flow.py`. It records checkpoint requests and decisions as append-only events through `ProjectStore`, enforces the order above, prevents overlapping pending checkpoints, and exposes `require_checkpoint_approval` for callers to gate their next action. The event history survives reopening the SQLite project store.

**Important boundary:** these records reflect decisions supplied by the conversation. They are not cryptographic proof of the user's identity or of message origin. The controller is a workflow/audit mechanism, not an authentication or authorization security boundary. A caller must explicitly invoke `require_checkpoint_approval` before its protected action; this helper does not automatically wrap every existing generator or CI operation.

## Corrections during intake

The user may correct any requirement at any time. The assistant must update the working specification, identify affected requirements and acceptance criteria, and present the revised brief for confirmation when the change is material. Earlier assumptions must be replaced when contradicted by the user's correction. Do not discard unrelated confirmed decisions.

## Corrections during active construction and resumable work

Use `lab/engine/project_change_flow.py` after the initial specification and implementation plan have been registered:

1. Initialize revision 1 of the reviewed specification and implementation plan with `initialize_project_revisions`. The snapshots and SHA-256 digests are appended to the existing `ProjectStore` event history.
2. When the user requests a material correction, prepare a revised specification and plan, then record them with `request_project_change`. Include the affected requirements, acceptance criteria, and task IDs. Use `affected_tasks: ["*"]` only when all tasks are affected.
3. A proposal remains pending and does not replace the active snapshots. Do not start new task work while any change awaits a decision.
4. Resolve the proposal as `approved`, `rejected`, or `changes_requested`. Only `approved` activates the next specification and plan revisions. Rejection leaves the active revisions unchanged. For `changes_requested`, revise the same change with `revise_project_change` and present it again; do not treat the request as approval.
5. Capture a task's revision context with `begin_project_task`. Before continuing or recording completion, call `require_current_task_context` (also invoked by `complete_project_task`). An approved change invalidates prior work contexts only for the task IDs declared as affected; unrelated task contexts remain usable.
6. After interruption, call `resume_project_work` to recover the active specification/plan snapshots, pending change proposals, latest task states, event history and recorded evidence. Preserve completed unrelated tasks; replan only affected work.

The change controller stores snapshots inside the append-only event log and therefore inherits `ProjectStore`'s credential-like-field rejection. Do not put credentials, tokens or private runtime data in project specifications, plans, change notes or task results. Store only project requirements and safe references to external artifacts.

**Important boundary:** this is a durable workflow and stale-task coordination mechanism, not identity authentication or a universal execution lock. Callers must use the task-context gate before protected work; other generators or external tools that do not call it are not automatically protected. The affected-task list is the explicit impact boundary, so inaccurate impact analysis can leave work incorrectly classified as unaffected. The approval events remain conversational records, not cryptographic proof of who issued a decision.

## Reporting discipline

Distinguish what the assistant has understood from what the generator can execute. A reviewed brief is not generated source; a successful contract validation is not a build; a generated project is not a remotely published or production-ready application. Report only checks that actually ran and identify skipped or unsupported work.
