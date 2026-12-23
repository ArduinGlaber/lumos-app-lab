# Lumos App Lab UI

Mobile-first interface shell for the Lumos App Lab product. It is separate from the frontend generated for user applications.

## Run locally

Requires Python 3.10 or newer. No third-party packages are needed.

    python3 lab/ui/serve.py

Open http://127.0.0.1:8766/ in a browser. The port can be changed with --port.

## Included

- Chat-first home screen with Create / Modify / Recover shortcuts.
- Projects screen with search, status filters, project summary and continue actions.
- Activity screen with filters and expandable test/change/lesson details.
- Responsive dark navy / violet / blue visual system, designed mobile-first.
- Local draft queue for typed prompts. Drafts are held in the current browser session only.

## Integration boundary

This is the first UI integration slice, not the completed product backend.

- Project and activity entries are initial display fixtures, not live repository records.
- The composer saves a local draft; it does not send a prompt to an AI model.
- Project continuation prepares a context prompt but does not retrieve repository state.
- The server returns 404 for /api/*; no project database, AI provider, GitHub connector, identity or background job service is configured.
- Fixture dates and status labels must not be treated as authoritative project state.

The next integration slice should add explicit services for project registry, activity/evidence, conversational orchestration and secure provider configuration. Keep those services separate from the generated-app runtime under lab/engine and lab/adapters.
