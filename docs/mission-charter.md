# Lumos App Lab — Mission Charter

**Status:** Governing architectural directive  
**Applies to:** The entire Lumos App Lab repository, its architecture, contracts, adapters, generators, workflows, tests, documentation and future development  
**Independence requirement:** Permanent

## 1. Mission

Lumos App Lab is an independent, general-purpose application factory operated through conversation with an AI development assistant.

Its purpose is to let a user describe an application in natural language and have the lab understand the request, plan the work, create or modify a project, work with its source repository, select the appropriate technology adapter, build and test it, diagnose failures, apply reviewed corrections, and preserve project state and evidence across sessions.

The lab is the product. Applications created with it are client projects, not the definition of the lab.

The long-term objective is not a collection of hard-coded demos or a single-purpose generator. It is a maintainable, extensible system capable of working across application domains, project sizes and technology stacks.

## 2. Architectural independence — non-negotiable

No individual application may define, constrain or contaminate the general architecture of Lumos App Lab.

In particular:

- Field Notes (also known in project history as Fichas Lumos) and Hello Lumos are validation projects and reference cases. They are not the product, architectural boundary, mandatory fixture or default workflow of the lab.
- WhatsApp Messenger is a separate product project that was paused because the lab was not yet sufficiently independent. It is the intended substantial project to resume after the lab demonstrates the required independent capabilities. It must not become a hard-coded dependency or dictate the lab's core architecture.
- Other applications must be supported on their own requirements, not by inheriting behavior from any of these projects.
- Product-specific source code, business rules, test data, fixtures, workflows, secrets and release processes must remain isolated from the generic core unless a component is demonstrably reusable and has a domain-neutral contract.
- A reference application's success does not prove that the factory is universal. Conversely, a limitation in one reference app must not be generalized into a universal restriction without architectural evidence.

This independence requirement takes precedence over convenience, short-term delivery pressure and optimizations for a single application.

## 3. Required factory capabilities

The lab is expected to grow toward the following end-to-end capabilities:

1. **Conversational understanding:** Interpret user goals, ask only for genuinely necessary product decisions, maintain project context and turn requirements into explicit, reviewable specifications.
2. **Project planning and creation:** Create projects from specifications, select a suitable stack and adapter, generate source files and explain capability boundaries.
3. **Existing-project modification:** Inspect repositories and source trees, understand impact, propose and generate changes, apply changes in isolation, and preserve reviewability and rollback options.
4. **Technology adapters:** Support multiple languages, frameworks, platforms and build systems through explicit, extensible adapter contracts. No single stack is mandatory for every project.
5. **Build and test orchestration:** Discover and run the checks appropriate to the selected project and adapter, report exactly what ran, collect artifacts and distinguish unit, integration, UI, emulator and physical-device evidence.
6. **Failure diagnosis and correction:** Trace failures to their responsible layer, propose or implement bounded fixes, and verify them with relevant regression tests.
7. **Durable project operations:** Track project identity, repository location, current state, decisions, revisions, events, artifacts, evidence and resumable work across sessions.
8. **Security and isolation:** Protect credentials and private data, isolate execution and worktrees, constrain tool permissions, validate inputs, and prevent one project from accessing or altering another without explicit authorization.
9. **Traceability and recovery:** Associate changes and build artifacts with source revisions and hashes; retain enough evidence to explain, reproduce, resume or safely roll back work.

These are target capabilities, not claims that every capability is already implemented. Documentation, status reports and UI must label each capability honestly as implemented, partial, planned or blocked.

## 4. Technology policy

- Python is the preferred primary language for the lab's own orchestration and for suitable generated applications.
- HTML, CSS and JavaScript are preferred for web interfaces where appropriate.
- SQLite is a suitable local persistence option where appropriate.
- Kotlin, Java, native Android, Compose, web stacks and other technologies must be supported through adapters when project requirements call for them.
- The default stack is a starting preference, not a universal constraint.
- A generator must reject or clearly mark unsupported requirements rather than silently producing an incomplete or misleading application.
- Reusable components must have domain-neutral interfaces and tests. Domain-specific behavior belongs in project code, project adapters or explicitly scoped examples.

## 5. Reference projects and validation policy

Reference projects are evidence tools, not architecture owners.

- Existing successful validation of Field Notes and Hello Lumos must be respected. Do not repeat their full test suites without a relevant code change, a clear regression risk or a specific evidence gap.
- When a reference project is used, state what it validates and what it does not validate.
- A successful build is not proof of correct runtime behavior; an API smoke test is not proof of UI behavior; emulator evidence is not physical-device evidence.
- Fixtures for a particular application must be explicitly scoped and must never become mandatory inputs for unrelated projects.
- The lab must be validated with projects that differ in domain and, as capabilities mature, in technology stack.

## 6. Learning from failures

Every meaningful failure encountered while developing or using the lab must produce reusable engineering knowledge:

1. Preserve the relevant logs, test output, environment and revision.
2. Identify the actual failing layer where evidence permits; label hypotheses as hypotheses.
3. Separate project-specific defects from adapter defects and core-lab defects.
4. Extract a general lesson only when it is supported by evidence.
5. Evaluate whether a shared component, contract, workflow or test should improve.
6. Add a regression test at the correct layer when practical.
7. Record the evidence, correction and remaining uncertainty in the learning log.

A lesson learned in a separate product repository may still improve the lab, but product code must not be copied into the lab core merely to make a test pass.

## 7. Safety, governance and repository discipline

- Keep work on isolated branches and reviewable pull requests. Protect `main`; do not merge, publish or deploy without the applicable authorization.
- Inspect the repository and relevant project context before structural changes.
- Prefer small, reversible changes with explicit scope and evidence.
- Do not execute untrusted project code with unrestricted credentials or access to unrelated projects.
- Keep secrets and private user data out of source control, APKs and public artifacts.
- Record provenance for generated artifacts, including the source revision and cryptographic hashes where applicable.
- Distinguish authorization to implement from authorization to merge, release or deploy.
- Do not claim a feature, test, fix or workflow is complete unless the repository state or execution evidence supports that claim.
- Preserve approved user-facing design decisions. Visual changes require an HTML5/CSS/JavaScript preview and user review before implementation or approval.

The project's Organic Driven Development (ODD) process remains the working method: Authorize, Explore, Resolve uncertainties, Dimension, Implement, Verify and Close. Graphify belongs to Explore for structural work when the tool is available; never claim it was run when it was not.

## 8. Explicitly paused work

APK/source recovery is paused and must not be resumed until the user explicitly authorizes it.

The lab's immediate strategic work is to remove application-specific coupling and close the general factory capability gaps. Do not divert effort into APK recovery or polishing already-validated reference applications.

## 9. Architecture review gate

Before accepting a change to the lab's core, contracts, adapters, generators or generic workflows, reviewers and automation should ask:

- Does this change solve a general lab capability or only a requirement of one product?
- Is its interface domain-neutral where it is intended to be shared?
- Are product-specific rules, fixtures and workflows isolated?
- Can an unrelated project use the capability without importing another project's assumptions?
- Are unsupported stacks and capabilities reported honestly?
- Are isolation, permissions, provenance and rollback considered?
- Are tests located at the correct layer, with reference-project regressions clearly labeled?
- Does the documentation distinguish current implementation from future intent?

A change that introduces an application-specific dependency into the generic core must be redesigned or rejected.

## 10. Priority for future work

The enduring priority is to make Lumos App Lab independently capable of creating and modifying applications across domains and technologies. Work should close the gaps in conversational orchestration, adapter extensibility, repository operations, build/test automation, safe execution, durable state and evidence.

Only after that capability is demonstrated should the paused WhatsApp Messenger project be resumed through the lab as a separate client project.

This charter governs future technical decisions. If older continuity notes, examples or implementation details conflict with this charter, preserve their historical value but follow this charter for current architecture and priorities.

## 11. Assistant-hosted operating architecture — permanent

Lumos App Lab is operated through an authorized conversational assistant, not by embedding a second AI chat product inside the lab.

- **The authorized assistant is the interface and model.** The user interacts with Lumos by conversing with that assistant, as in a normal conversation. The assistant provides the reasoning and conversational experience; no single assistant product is part of the architecture.
- **The GitHub repository is the lab.** The Lumos App Lab repository is the durable source of truth for its governing instructions, tools, tests, reusable knowledge and implementation. The assistant uses the repository and authorized GitHub capabilities to inspect, create, modify, test and document the lab.
- **Client projects stay independent.** Applications managed by Lumos live in their own repositories and remain separate from the lab's core.
- **No provider/API dependency for assistant operation.** Do not embed or duplicate the assistant in a standalone Lumos app. Do not add or require an external AI provider, model endpoint, API key or paid provider subscription for the user to converse with the assistant and operate the lab.
- **No assumed assistant app or MCP product.** Do not reinterpret this architecture as a request to build an assistant-specific app, Apps SDK app, MCP server, custom connector or separately installable application. Such an integration requires an explicit user request.
- **Access must be evidenced.** Do not claim that the assistant can read or write a repository unless the active connection and permissions have been verified. Read access and write access are distinct capabilities.
- **Truthfulness is mandatory.** Never invent repository contents, current branches/PRs, capabilities, integrations, test runs, results or evidence. State what was actually inspected or executed; distinguish verified facts from inference and pending verification. If not checked, say so.

- **Mobile-only operation.** The user's only terminal is a mobile phone with poor connectivity. GitHub is the cloud repository and durable state, and GitHub Actions is the build, emulator and verification engine. Work must be asynchronous, resumable from repository state, economical with the user's bandwidth and free of any local-build requirement. Android end-to-end is the current factory priority.

This section is a permanent architectural constraint and overrides earlier provider-centric, API-backed or standalone-chat proposals wherever they conflict. Historical code or PRs that conflict must be reviewed and reconciled; do not silently claim they have been removed or adapted.

## 12. Manual GitHub repository handoff

Client repositories are created manually by the user in GitHub. The user supplies the repository URL through the conversation; the assistant verifies repository identity, access and base revision, then operates only through authorized GitHub actions on an isolated working branch and reviewable pull request. The local Lab engine is not assumed to have GitHub credentials or remote execution capability. Creation, remote publication, build, test, artifact and PR outcomes must be reported separately. The default branch is never modified directly, and merge, release or deployment requires explicit authorization. The operational protocol is [`docs/chatgpt-github-operations.md`](chatgpt-github-operations.md).
