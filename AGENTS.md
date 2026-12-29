# Lumos App Lab agent instructions

Before every development, modification, recovery, or validation task:

1. Read `docs/learning-log.md` for the human-readable incident history.
2. Read `lab/knowledge/lessons.json` and run `python3 lab/knowledge/load_lessons.py --area all` (or the relevant areas) before planning changes.
3. Apply relevant active lessons; treat closed lessons as historical evidence, not active rules unless a regression reopens them.
4. For every new failure or meaningful discovery, investigate the root cause, classify the responsible layer, record evidence and a reusable rule, add or update a regression test where appropriate, and update both the human log and machine-readable catalog.
5. Do not mark a lesson closed until a regression test passes in a run linked from the entry.
6. Keep run evidence, build outcome, test outcome, artifact availability, and validation scope distinct.
7. Never claim Graphify was run unless the tool was actually available and executed.

GitHub Actions must load the relevant machine-readable lessons into the job summary before running the corresponding checks. The catalog is versioned with the repository; it is not assistant account memory and is not automatically injected into unrelated chats.

## Governing mission

Read `docs/mission-charter.md` before making architectural or product-direction decisions. It is the source of truth for Lumos App Lab's mission and permanent constraints.

Keep implementation focused on the actual factory capabilities the charter requires. Prefer the smallest working, reusable solution over extra abstractions, frameworks, process layers, documentation or tests that do not materially advance or protect those capabilities. Do not build scaffolding merely to demonstrate that scaffolding exists.

Do not optimize the lab around Field Notes, Hello Lumos, WhatsApp Messenger or any other client project. Treat reference apps as evidence only; prioritize making the lab independently able to create and modify unrelated applications across supported technology stacks.

For each proposed change, be able to state which real capability gap it closes and how that capability will be verified. If it does not close or protect a material gap, do not add it.

## Assistant-hosted operating architecture — mandatory

- An authorized conversational assistant is the interface and AI model used to operate Lumos App Lab. The user must be able to work with the lab by talking to that assistant in an ordinary conversation. The assistant is interchangeable: ChatGPT, Muse or a successor may operate the lab, because the durable knowledge lives in this repository, not in any assistant account.
- The Lumos App Lab GitHub repository is the durable source of truth for the lab's mission, instructions, tools, tests, reusable engineering knowledge and implementation. The assistant uses the repository and its authorized tools to inspect, create, modify, test and document the lab and its client projects.
- Client application repositories remain independent projects managed by the lab; they must not be absorbed into or coupled to the lab repository.
- Do not embed or duplicate the assistant in a standalone Lumos application. Do not add, require, configure or charge for an external AI provider/API, API key, or model endpoint as a prerequisite for the assistant to converse with or operate the lab.
- Do not assume that the user wants an assistant-specific app, Apps SDK application, MCP server, custom connector or separately installable product. Build such an integration only if the user explicitly asks for it.
- Do not describe GitHub access as available or writable unless the active connection and permissions have been verified. Distinguish repository read access from write access, and use only authorized operations.
- Before proposing or implementing architecture, read this section and the mission charter, inspect the current repository state and relevant existing work, and reconcile new plans with these directives.
- Never invent repository state, capabilities, integrations, test executions, results or evidence. Clearly label verified facts, assumptions/inferences and unverified or pending work. If something was not checked or executed, say so plainly.
- These rules supersede older provider-centric or standalone-chat architecture proposals wherever they conflict.

## Assistant entry point

Any authorized conversational assistant may operate this lab; none is part of
the architecture. A newly connected assistant reads
[`docs/assistant-onboarding.md`](docs/assistant-onboarding.md) first. A work
order JSON ([`docs/work-order.md`](docs/work-order.md)) can also be executed
by GitHub Actions with no assistant present, within the generator families
that actually exist.

## Mobile + GitHub Actions operating model — mandatory

- The user's only terminal is a mobile phone with poor connectivity. GitHub is the cloud repository and durable state; GitHub Actions is the build, emulator and verification engine. Never design a workflow that requires a local build, a desktop IDE or large downloads to the phone.
- Work must be asynchronous and resumable: briefs, contracts, decisions, evidence and blockers live in GitHub (repository, issues, pull requests), never only in a chat. Any authorized assistant must be able to resume from repository state.
- Prefer small commits, small artifacts (the arm64 APK for the user's phone, not bulk bundles), text summaries readable on a poor connection, retryable jobs and notifications only when something fails, completes a milestone or needs a user decision.
- Android end-to-end is the current factory priority: description -> contract -> generation -> APK -> emulator evidence -> installation on the user's phone.

## Conversational application creation — mandatory

For every new application request, follow [the conversational creation protocol](docs/conversational-creation-protocol.md).

- The user describes the application naturally in this conversation; do not ask them to repeat the brief in a separate UI.
- Collaboratively clarify only decisions that materially affect behavior, data/privacy, platform, or delivery. Ask one essential question at a time.
- Keep confirmed requirements, assumptions, unresolved questions, unsupported requests and deferred scope distinct.
- Produce a reviewable project brief and acceptance criteria before invoking generation.
- Never invoke project creation while brief.open_questions is non-empty.
- Require explicit user approval of the reviewed specification before any state-changing creation action.
- After project registration, use `lab/engine/approval_flow.py` for ordered implementation-plan, implementation, verification and delivery checkpoints; require the preceding checkpoint approval before the next protected action.
- Treat checkpoint events as an audit/workflow record, not proof of user identity or message origin. Never claim cryptographic or authenticated approval.
- A later user correction supersedes the relevant earlier draft decision; update the specification and re-present affected scope before continuing.
- During active project work, use `lab/engine/project_change_flow.py` to initialize versioned specification/plan snapshots, record corrections as pending change proposals, and activate new revisions only after an approved decision.
- Declare affected requirements, acceptance criteria and task IDs for every proposed change; use `*` only when all tasks are affected. Do not start tasks while a change is pending. Capture task revision context with `begin_project_task`, call `require_current_task_context` before continuing or completing work, and record completion through `complete_project_task`.
- Use `resume_project_work` to reconstruct active revisions, pending changes, task state, events and evidence after interruption. Treat these records as workflow continuity, not user authentication.
- The authorized assistant remains the model and conversational interface. Do not add an external AI provider, API key, embedded chatbot or replacement chat interface.

## Manual GitHub repository handoff

For client-project creation and modification, follow [`docs/chatgpt-github-operations.md`](docs/chatgpt-github-operations.md). The user creates a client repository manually and supplies its GitHub URL in the conversation. The assistant normalizes and verifies the repository, performs authorized branch/commit/PR operations, and records evidence. The local Lab engine must not claim remote GitHub publication or remote test execution unless those operations actually occurred. Client repositories remain independent; never write to their default branches or merge/release without explicit authorization.
