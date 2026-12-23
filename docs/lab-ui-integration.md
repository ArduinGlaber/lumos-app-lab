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

## Not implemented yet

The chat now reaches a real configured AI provider, but this first increment is conversational only: it has no tool execution and cannot yet create source files, modify repositories, build or test projects. Do not describe a chat response as completed project work. Conversation history is held in the current browser page and is not yet durable. Live GitHub/repository synchronization, job queue and user authentication are also not connected. The SQLite registry and activity/evidence API remain local-only and are not a multi-user or remote service.

## Next integration increments

1. Add safe assistant tools that turn a user-approved brief into a validated project contract, register it, and invoke only the selected trusted adapter.
2. Add repository discovery and isolated modification workflows with explicit approval gates and evidence capture.
3. Extend adapter coverage and build/test orchestration beyond the current Python/WebView scaffold.
4. Add browser-level interaction tests for chat, project resume and activity filtering.

## Validation boundaries

The Python tests verify the static server and presence of the UI contract. They do not prove browser rendering, touch interaction on Android, WebView behavior or backend integration. Those remain separate validation gates.
