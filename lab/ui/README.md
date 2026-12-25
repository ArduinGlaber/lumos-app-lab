# Lumos App Lab UI

Mobile-first interface shell for the Lumos App Lab product. It is separate from the frontend generated for user applications.

## Run locally

Requires Python 3.10 or newer. No third-party packages are needed.

    python3 lab/ui/serve.py

Open http://127.0.0.1:8766/ in a browser. The port can be changed with --port.

The server creates a durable SQLite project database at:
- `~/.local/share/lumos-app-lab/projects.sqlite3` by default.
- Set `LUMOS_PROJECT_DB` to use another file path.

## Included

- Chat-first home screen with Create / Modify / Recover shortcuts.
- Projects screen with search, status filters, project summary and continue actions.
- Activity screen with filters and expandable test/change/lesson details.
- Responsive dark navy / violet / blue visual system, designed mobile-first.
- Local draft queue for typed prompts. Drafts are held in the current browser session only.
- Loopback-only JSON API backed by the SQLite project registry.

## Project API

- `GET /api/projects` — list persisted projects.
- `POST /api/projects` — create a project record.
- `GET /api/projects/{project_id}` — resume project state, events and evidence.
- `PATCH /api/projects/{project_id}` — update fields with an expected revision.
- `POST /api/projects/{project_id}/events` — append an activity event.
- `POST /api/projects/{project_id}/evidence` — append test/build/artifact/device evidence.
- `GET /api/activity` — aggregate persisted events and evidence.
- `GET /healthz` — health check.

The API accepts only loopback binding and loopback Host headers. It is not authenticated for remote access and must not be exposed on a LAN or public interface. Credential-like fields are rejected by the project store; secrets belong in a separate secret manager/environment.

## Integration boundary

This is an incremental integration slice, not the completed product backend.

- The Projects and Activity screens now load persisted records from the local API. Approved sample fixtures remain as a fallback when the database is empty.
- The composer saves a local draft; it does not send a prompt to an AI model.
- Project continuation retrieves the persisted project snapshot, events and evidence, then prepares a prompt draft. It does not retrieve repository source or invoke a coding agent.
- No GitHub checkout/edit/commit executor, identity system or background job service is configured.
- The project API stores evidence metadata; it does not download or verify external reports/artifacts.
- The SQLite store has an initial schema but no migration framework yet.

The next integration slice should add a project-creation orchestration path, repository inspection/execution services, and secure provider configuration.
- The workspace UI does not yet provide a conversational AI provider or create projects automatically from a chat request; records can be registered through the project API or `python lab/engine/register_project.py contract.json`.
 Keep those services separate from the generated-app runtime under `lab/engine` and `lab/adapters`.
