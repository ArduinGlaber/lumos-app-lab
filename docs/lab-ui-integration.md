# Lumos App Lab product interface

## Purpose and boundary

The product interface in lab/ui/ is an optional local read-only dashboard for project status and activity. It is not the conversational interface. The user speaks with ChatGPT in the ChatGPT conversation; ChatGPT operates the Lab repository and independent client repositories through authorized GitHub tools.

The dashboard does not contain a chat composer, chat history, model, AI provider, API endpoint or credentials. It is not published, embedded in ChatGPT, or automatically synchronized with GitHub.

## Current implementation

- Responsive HTML/CSS/JavaScript dashboard with two destinations: Projects and Activity.
- Project and activity views are populated from the local SQLite registry; no client application is presented as default Lab data.
- Python standard-library loopback server backed by the durable SQLite project registry.
- Project listing, project resume snapshots, activity events and build/test/artifact evidence.
- Contract registration, project updates with optimistic revision checks, append-only events and evidence endpoints.
- Project search and status filters.
- Expandable activity details.
- Empty or unavailable registries remain empty; examples are never presented as live data.
- Python regression tests cover assets, UI contract, health endpoint, security headers, registry CRUD/resume, event/evidence persistence and contract registration.

## Project creation and modification

The local Python engine currently validates project contracts, generates a domain-neutral Python/WebView scaffold outside the Lab source repository, performs the checks it supports, initializes a local Git repository and records local events/evidence. Unsupported stacks are marked blocked rather than routed through an unrelated generator.

The user creates a client repository manually in GitHub and supplies its URL in the ChatGPT conversation. ChatGPT then follows the operational protocol in docs/chatgpt-github-operations.md: verify repository identity and access, inspect the base revision, generate or modify source, use an isolated working branch, publish only authorized changes, validate what can actually be tested, and open a reviewable pull request. Client repositories remain independent of Lumos App Lab.

This is a ChatGPT-hosted operating workflow, not a claim that the local Python engine can authenticate to GitHub, clone arbitrary repositories, execute remote workflows or publish changes on its own. Local generation, remote publication, build, tests, artifacts and PR creation are distinct outcomes and must be reported separately.

## Run the optional dashboard locally

From the repository root:

```sh
python3 lab/ui/serve.py
```

Open the loopback URL printed by the server. The dashboard is local and read-only with respect to project execution; it is not the place to submit application instructions.

## Remaining capability boundaries

- The generic starter currently supports Android + Python/WebView across application domains and creates a scaffold, not a complete domain-specific application.
- Other stacks require executable, tested adapters.
- Build/test orchestration depends on the selected adapter and available execution environment.
- The local SQLite registry and activity/evidence API are local-only; they are not a remote multi-user service.
- Conversation history and project context are maintained in the ChatGPT conversation and GitHub/project records, not by a separate local chat service.

## Validation boundaries

Python tests verify the local dashboard contract and server behavior. They do not prove browser rendering, Android touch interaction, WebView behavior or a target application's runtime correctness. Those require separate, explicitly reported validation evidence.
