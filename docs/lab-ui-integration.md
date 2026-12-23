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
- Initial project/activity fixtures to exercise the approved presentation.
- Project search and status filters.
- Expandable activity details.
- Project summary dialog and continue actions that prepare a chat prompt.
- Session-only draft queue, explicitly marked as not sent.
- Python standard-library static server bound to loopback by default.
- Python regression tests for assets, UI contract, health endpoint, security headers and unimplemented API boundary.

## Not implemented yet

No AI provider, conversation backend, project database, live GitHub/repository synchronization, job queue, authentication, or persistent activity service is connected. The UI must not imply that local fixtures are live data or that a draft has been sent. These capabilities require separate service contracts, security decisions and tests.

## Next integration increments

1. Define persisted project identity and recovery snapshots, including repository/branch/commit, stack, approved decisions, actual state, test/build evidence and next action.
2. Define the activity/event schema with links to runs, artifacts, failures, root causes, regressions and lessons.
3. Add a secure conversational orchestration service and provider configuration; keep secrets out of browser storage and repository artifacts.
4. Connect the three UI views to those services and replace fixtures only when backed by real records.
5. Add browser-level interaction tests, then Android WebView integration tests where the delivery target requires them.

## Validation boundaries

The Python tests verify the static server and presence of the UI contract. They do not prove browser rendering, touch interaction on Android, WebView behavior or backend integration. Those remain separate validation gates.
