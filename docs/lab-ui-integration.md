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
- Initial project/activity fixtures to exercise the approved presentation when the local API is unavailable.
- Python standard-library loopback UI/API server backed by the durable SQLite project registry.
- Live project listing, project resume snapshots, activity events and build/test/artifact evidence.
- Contract registration, project updates with optimistic revision checks, append-only events and evidence endpoints.
- Project search and status filters.
- Expandable activity details.
- Project summary dialog and continue actions that prepare a chat prompt.
- Session-only draft queue, explicitly marked as not sent.
- Python standard-library server bound to loopback by default, with Host-header validation and security headers.
- Empty live registries explicitly clear demo fixtures so examples are not mistaken for persisted records.
- Python regression tests for assets, UI contract, health endpoint, security headers, registry CRUD/resume, event/evidence persistence and contract registration.

## Not implemented yet

No AI provider or conversational orchestration backend, live GitHub/repository synchronization, job queue, or user authentication is connected. The SQLite registry and activity/evidence API are local-only and are not a multi-user or remote service. The chat composer still saves session-only drafts; it does not send messages to an assistant. The UI must not imply that local fixtures are live data or that a draft has been sent. These remaining capabilities require separate service contracts, security decisions and tests.

## Next integration increments

1. Connect the local registry to a real conversational orchestration service and provider configuration; keep secrets out of browser storage and repository artifacts.
2. Add GitHub/repository discovery and synchronization with explicit approval gates, isolated worktrees and evidence capture.
3. Add browser-level interaction tests for empty/live/error states, project resume and activity filtering.
4. Add Android WebView integration tests for the actual Lab workspace when it becomes an Android-delivered product.

## Validation boundaries

The Python tests verify the static server and presence of the UI contract. They do not prove browser rendering, touch interaction on Android, WebView behavior or backend integration. Those remain separate validation gates.
