# Conversational application creation protocol

## Purpose

This protocol defines how ChatGPT turns a user's natural-language description into a reviewable Lumos project specification. The conversation takes place in ChatGPT itself. This is not a separate chat UI, an embedded model, or an external AI-provider integration.

The user may describe the application in a single message or over many conversational turns, including by voice transcription. ChatGPT is responsible for consolidating those turns into one coherent brief.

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

## Corrections during intake

The user may correct any requirement at any time. ChatGPT must update the working specification, identify affected requirements and acceptance criteria, and present the revised brief for confirmation when the change is material. Earlier assumptions must be replaced when contradicted by the user's correction. Do not discard unrelated confirmed decisions.

## Reporting discipline

Distinguish what ChatGPT has understood from what the generator can execute. A reviewed brief is not generated source; a successful contract validation is not a build; a generated project is not a remotely published or production-ready application. Report only checks that actually ran and identify skipped or unsupported work.
