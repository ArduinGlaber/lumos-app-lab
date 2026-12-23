#!/usr/bin/env python3
"""Serve the Lumos App Lab UI and its loopback-only project registry API."""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

WEB_ROOT = Path(__file__).resolve().parent
LAB_ROOT = WEB_ROOT.parent
ENGINE_ROOT = LAB_ROOT / "engine"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))
if str(WEB_ROOT) not in sys.path:
    sys.path.insert(0, str(WEB_ROOT))

from ai_provider import (  # noqa: E402
    AIProviderError,
    AIProviderNotConfigured,
    complete_message as complete_ai_message,
    public_provider_status,
)
from project_store import ProjectConflictError, ProjectStore, ProjectStoreError  # noqa: E402
from register_project import register_project_data  # noqa: E402
from project_creation import create_project_from_spec, create_project_tool_definition  # noqa: E402


PROJECT_PATH = re.compile(r"^/api/projects/([a-z0-9][a-z0-9-]{1,48})$")
EVENT_PATH = re.compile(r"^/api/projects/([a-z0-9][a-z0-9-]{1,48})/events$")
EVIDENCE_PATH = re.compile(r"^/api/projects/([a-z0-9][a-z0-9-]{1,48})/evidence$")
MAX_REQUEST_BYTES = 1_000_000
LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class LabUIHandler(SimpleHTTPRequestHandler):
    """Static UI server with explicit JSON API routes and security headers."""

    project_store: ProjectStore | None = None

    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def parse_request(self):
        if not super().parse_request():
            return False
        host_headers = self.headers.get_all("Host", [])
        request_host = urlsplit("//" + host_headers[0]).hostname if len(host_headers) == 1 else None
        if request_host not in LOOPBACK_HOSTS:
            self.send_error(421, "This local service only accepts one loopback Host header.")
            return False
        return True

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; style-src 'self'; script-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'",
        )
        super().end_headers()

    def _json_response(self, payload, status=200):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _read_json(self):
        content_type = self.headers.get("Content-Type", "").split(";", 1)[0].strip().lower()
        if content_type != "application/json":
            raise ValueError("Content-Type must be application/json.")
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError as exc:
            raise ValueError("Invalid Content-Length.") from exc
        if size < 1 or size > MAX_REQUEST_BYTES:
            raise ValueError("Request body must be between 1 byte and 1 MB.")
        try:
            value = json.loads(self.rfile.read(size))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise ValueError("Request body must contain valid JSON.") from exc
        if not isinstance(value, dict):
            raise ValueError("Request JSON root must be an object.")
        return value

    def _store(self) -> ProjectStore:
        if self.project_store is None:
            raise RuntimeError("Project store is not configured.")
        return self.project_store

    def _api_error(self, error):
        if isinstance(error, ProjectConflictError):
            return self._json_response({"error": str(error)}, 409)
        if isinstance(error, ProjectStoreError):
            status = 404 if str(error).startswith("Unknown project:") else 409 if "already exists" in str(error) else 400
            return self._json_response({"error": str(error)}, status)
        if isinstance(error, ValueError):
            return self._json_response({"error": str(error)}, 400)
        return self._json_response({"error": "Internal server error."}, 500)

    def _project_activity(self):
        store = self._store()
        activity = []
        for project in store.list_projects():
            for event in store.events_for(project["project_id"]):
                activity.append({
                    "project_id": project["project_id"],
                    "project_name": project["name"],
                    "kind": "event",
                    **event,
                })
            for evidence in store.evidence_for(project["project_id"]):
                activity.append({
                    "project_id": project["project_id"],
                    "project_name": project["name"],
                    "kind": "evidence",
                    **evidence,
                })
        activity.sort(
            key=lambda item: item.get("occurred_at") or item.get("created_at") or "",
            reverse=True,
        )
        return activity

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            return self._json_response({"status": "ok", "service": "lumos-lab-ui"})
        if path == "/api/ai/status":
            try:
                return self._json_response(public_provider_status())
            except AIProviderError as error:
                return self._json_response({"configured": False, "error": str(error)}, 503)
        if path == "/api/projects":
            return self._json_response(self._store().list_projects())
        if path == "/api/activity":
            return self._json_response(self._project_activity())
        match = PROJECT_PATH.fullmatch(path)
        if match:
            try:
                return self._json_response(self._store().resume_project(match.group(1)))
            except ProjectStoreError as error:
                return self._api_error(error)
        if path.startswith("/api/"):
            return self._json_response({"error": "API route not found."}, 404)
        if path == "/":
            self.path = "/index.html"
        return super().do_GET()

    def do_POST(self):
        path = urlsplit(self.path).path
        try:
            payload = self._read_json()
            if path == "/api/chat":
                mission_path = Path(__file__).resolve().parents[2] / "docs" / "mission-charter.md"
                mission = mission_path.read_text(encoding="utf-8") if mission_path.is_file() else (
                    "Lumos App Lab is a general-purpose application factory. "
                    "Do not invent capabilities or claim actions that were not executed."
                )
                system_prompt = (
                    "You are the conversational development assistant for Lumos App Lab. "
                    "Follow this governing mission charter:\n\n" + mission + "\n\n"
                    "Be concise and practical. Ask only for essential missing product decisions. "
                    "You have one project-creation tool. Call it only when the user explicitly asks you "
                    "to create a new application and you have enough information to draft its contract. "
                    "Do not call it for brainstorming, explanations or modification requests. "
                    "The generic generators currently create Android Python/WebView, native Kotlin/Compose Android, or web Python/HTML/CSS/JS+SQLite scaffolds across domains; "
                    "it does not implement the app's business workflows, build an APK or publish remotely. "
                    "Never claim those later stages are complete. Never ask the user to paste passwords, "
                    "API keys or tokens into chat; use server-side environment variables or secret references."
                )
                result = complete_ai_message(
                    payload.get("messages"),
                    system_prompt,
                    tools=create_project_tool_definition(),
                )
                tool_calls = result["tool_calls"]
                if tool_calls:
                    if len(tool_calls) != 1:
                        raise AIProviderError("Only one project-creation action may run per message.")
                    if not isinstance(tool_calls[0], dict):
                        raise AIProviderError("The assistant returned an invalid project action.")
                    function = tool_calls[0].get("function", {})
                    if not isinstance(function, dict):
                        raise AIProviderError("The assistant returned an invalid project action.")
                    if function.get("name") != "create_project_from_spec":
                        raise AIProviderError("The assistant requested an unsupported Lab action.")
                    arguments = function.get("arguments", "{}")
                    if isinstance(arguments, str):
                        try:
                            arguments = json.loads(arguments)
                        except json.JSONDecodeError:
                            raise AIProviderError("The assistant returned invalid project-tool arguments.") from None
                    if not isinstance(arguments, dict) or set(arguments) != {"project_spec"}:
                        raise AIProviderError("The assistant returned an invalid project specification.")
                    try:
                        project_result = create_project_from_spec(
                            arguments["project_spec"], self._store().database_path
                        )
                    except (ValueError, RuntimeError, OSError) as error:
                        return self._json_response({
                            "reply": "No pude completar la creación del proyecto: " + str(error),
                            "project": {"status": "error"},
                        })
                    return self._json_response({
                        "reply": project_result["message"],
                        "project": project_result,
                    })
                return self._json_response({"reply": result["content"]})
            if path == "/api/projects/register":
                state = register_project_data(payload, self._store().database_path)
                return self._json_response(state, 201)
            if path == "/api/projects":
                project = self._store().create_project(payload)
                return self._json_response(project, 201)
            match = EVENT_PATH.fullmatch(path)
            if match:
                event_payload = payload.get("payload", {})
                if not isinstance(event_payload, dict):
                    raise ValueError("Event payload must be an object.")
                event_id = self._store().record_event(
                    match.group(1), payload.get("event_type"), event_payload
                )
                return self._json_response({"event_id": event_id}, 201)
            match = EVIDENCE_PATH.fullmatch(path)
            if match:
                evidence_id = self._store().record_evidence(match.group(1), payload)
                return self._json_response({"evidence_id": evidence_id}, 201)
            return self._json_response({"error": "API route not found."}, 404)
        except AIProviderNotConfigured as error:
            return self._json_response({"error": str(error)}, 503)
        except AIProviderError as error:
            return self._json_response({"error": str(error)}, 502)
        except (ProjectStoreError, ValueError) as error:
            return self._api_error(error)

    def do_PATCH(self):
        path = urlsplit(self.path).path
        match = PROJECT_PATH.fullmatch(path)
        if not match:
            return self._json_response({"error": "API route not found."}, 404)
        try:
            payload = self._read_json()
            expected_revision = payload.get("expected_revision")
            changes = payload.get("changes")
            if not isinstance(changes, dict):
                raise ValueError("changes must be an object.")
            project = self._store().update_project(
                match.group(1), changes, expected_revision=expected_revision
            )
            return self._json_response(project)
        except (ProjectStoreError, ValueError) as error:
            return self._api_error(error)

    def do_DELETE(self):
        if urlsplit(self.path).path.startswith("/api/"):
            return self._json_response({"error": "Delete is not exposed by this API."}, 405)
        return self._json_response({"error": "Method not allowed."}, 405)

    def log_message(self, format, *args):
        if os.environ.get("LUMOS_UI_ACCESS_LOG") == "1":
            super().log_message(format, *args)


def make_server(
    host: str = "127.0.0.1",
    port: int = 8766,
    store: ProjectStore | None = None,
) -> ThreadingHTTPServer:
    """Create a loopback-only UI/API server with an injectable durable store."""
    if host not in LOOPBACK_HOSTS:
        raise ValueError("Lumos UI/API currently binds to loopback only; remote access is not authenticated.")
    if store is None:
        database_path = os.environ.get(
            "LUMOS_PROJECT_DB",
            str(Path.home() / ".local" / "share" / "lumos-app-lab" / "projects.sqlite3"),
        )
        store = ProjectStore(database_path)

    class BoundLabUIHandler(LabUIHandler):
        project_store = store

    return ThreadingHTTPServer((host, port), BoundLabUIHandler)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=os.environ.get("LUMOS_UI_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("LUMOS_UI_PORT", "8766")))
    args = parser.parse_args()
    server = make_server(args.host, args.port)
    print(f"Lumos App Lab UI: http://{args.host}:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
