# Lumos App Lab product interface

## Purpose and boundary

The product interface lives in lab/ui/. It is not the web interface emitted by the project generator and does not change the frontend embedded in generated Android applications.

The approved first delivery is a mobile-first, chat-centred shell with three primary destinations:

1. Chat — default workspace and primary way to instruct the laboratory. Create, Modify and Recover are shortcuts, not mandatory modes.
2. Projects — searchable cards showing purpose, current status, current work point, next step and last update. Continuing a project must eventually restore its persisted context.
3. Activity — inspectable record of changes, tests, failures, root causes, solutions and reusable lessons.

The visual system uses deep navy, violet/blue accents, shared typography and card language, and bottom navigation. Android is the first layout target; wider screens progressively expand the content grid.

## Current implementation slice

- Responsive HTML/CSS/JavaScript screens and navigation.
- Project and activity views are populated only from the live SQLite registry; no client application is presented as default Lab data.
- Python standard-library loopback UI/API server backed by the durable SQLite project registry.
- Live project listing, project resume snapshots, activity events and build/test/artifact evidence.
- Contract registration, project updates with optimistic revision checks, append-only events and evidence endpoints.
- Project search and status filters.
- Expandable activity details.
- Project summary and continue actions that restore the saved project context into the chat composer.
- A real chat composer that sends conversation history to the local server API and renders user/assistant replies.
- Python standard-library server bound to loopback by default, with Host-header validation and security headers.
- Empty or unavailable registries remain empty; example projects are never shown as live data.
- Python regression tests for assets, UI contract, health endpoint, security headers, registry CRUD/resume, event/evidence persistence and contract registration.

## Conversational provider

The local server exposes:
- `GET /api/ai/status`: reports whether the server has provider settings, without returning credentials.
- `POST /api/chat`: accepts a bounded user/assistant message history and returns an assistant reply.

The provider uses an OpenAI-compatible Chat Completions endpoint. Configure it in the server process environment:
- `LUMOS_AI_BASE_URL` (optional; defaults to `https://api.openai.com/v1`)
- `LUMOS_AI_API_KEY` (required)
- `LUMOS_AI_MODEL` (required)

The API key remains server-side. Remote provider URLs must use HTTPS; HTTP is accepted only for loopback tests. Requests have bounded history and timeouts, provider errors are sanitized, and the system prompt is loaded from `docs/mission-charter.md`.

### Run locally

From the repository root, configure the provider in the server environment and start the local UI:

```sh
export LUMOS_AI_API_KEY="your-provider-key"
export LUMOS_AI_MODEL="your-model-name"
# Optional: export LUMOS_AI_BASE_URL="https://your-openai-compatible-provider/v1"
# Optional: export LUMOS_PROJECTS_DIR="$HOME/LumosProjects"
python3 lab/ui/serve.py
```

Open the loopback URL printed by the server. Do not put provider credentials in browser storage, project contracts or source files.

## Current capability and remaining gaps

The assistant now has one narrowly scoped tool: create a project from a validated contract using a registered domain-neutral starter. It currently supports Android with Python/WebView, native Android with Kotlin/Jetpack Compose, and browser-based web projects with Python, HTML/CSS/JavaScript and SQLite. On an explicit create request it validates the contract, rejects common embedded credential patterns, generates the scaffold outside the Lab source repository, performs Python compilation and JavaScript syntax checks when Node.js is available, initializes a local Git repository and records the commit, events and evidence in SQLite. Unsupported stacks are registered as blocked; they are never routed into an unrelated generator.

This is a real creation vertical slice, not a universal generator. The available starters cover Android + Python/WebView, native Android + Kotlin/Compose, and web + Python/HTML/CSS/JavaScript/SQLite across application domains; all produce scaffolds rather than domain-specific business workflows. It does not build an APK, publish a remote repository, or implement the app's full acceptance criteria. Modification tools, GitHub/repository synchronization, general build/test orchestration, job queue and user authentication remain unimplemented. Conversation history is held in the current browser page and is not yet durable. The SQLite registry and activity/evidence API remain local-only and are not a multi-user or remote service.

Generated projects are stored outside the Lab source repository. Configure `LUMOS_PROJECTS_DIR` to select the local workspace root; otherwise the server uses `~/.local/share/lumos-app-lab/projects`. The assistant tool never executes generated application code.

## Next integration increments

1. Add safe inspection and reviewed modification tools for existing repositories, reusing isolated worktrees and preserving approval gates.
2. Add build/test orchestration that invokes the checks declared by each trusted adapter and records artifacts and evidence.
3. Extend build/test orchestration so the assistant can request adapter-specific checks and collect their artifacts and evidence, not only rely on static CI workflows.
4. Make conversation and project context resumable across sessions.

## Validation boundaries

The Python tests exercise the generated web server HTTP/SQLite endpoints and static-file boundary. They do not prove real browser rendering, Android touch interaction, WebView behavior, production hosting or production security. Those remain separate validation gates.
