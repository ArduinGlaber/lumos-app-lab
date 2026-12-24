from __future__ import annotations

import importlib.util
import http.client
import json
import tempfile
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
SPEC = importlib.util.spec_from_file_location("lab_ui_serve", UI / "serve.py")
server_module = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(server_module)


class LabUITests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        store = server_module.ProjectStore(Path(self.temp.name) / "projects.sqlite3")
        self.server = server_module.make_server(port=0, store=store)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=3)
        self.temp.cleanup()

    def request_json(self, path, payload=None, method=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {} if data is None else {"Content-Type": "application/json"}
        request = Request(self.base + path, data=data, headers=headers, method=method)
        with urlopen(request, timeout=3) as response:
            body = response.read()
            return response.status, json.loads(body) if body else None, response.headers

    def test_ui_assets_are_a_chatgpt_hosted_read_only_dashboard(self):
        html = (UI / "index.html").read_text(encoding="utf-8")
        css = (UI / "styles.css").read_text(encoding="utf-8")
        js = (UI / "app.js").read_text(encoding="utf-8")
        for section in ('data-screen="projects"', 'data-screen="activity"'):
            self.assertIn(section, html)
        for nav in ('data-nav="projects"', 'data-nav="activity"'):
            self.assertIn(nav, html)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("grid-template-columns:repeat(2,minmax(0,1fr))", css)
        self.assertEqual(html.count("data-nav="), 2)
        self.assertIn('id="project-list"', html)
        self.assertIn('id="activity-list"', html)
        self.assertIn('fetch("/api/projects"', js)
        self.assertIn('fetch("/api/activity"', js)
        self.assertIn("renderProjects(projectRows);", js)
        self.assertIn("renderActivity(activityRows);", js)
        self.assertIn("Aún no hay actividad registrada en SQLite local.", js)
        self.assertNotIn('data-screen="chat"', html)
        self.assertNotIn('data-nav="chat"', html)
        self.assertNotIn("/api/chat", html + js)
        self.assertNotIn("/api/ai/status", html + js)
        self.assertNotIn("LUMOS_AI_API_KEY", html + js)
        self.assertNotIn("sessionStorage", js)
        self.assertNotIn("lumos-ui-drafts", js)
        self.assertNotIn("Fichas Lumos", html + js)
        self.assertNotIn("datos de ejemplo", html.lower())

    def test_local_server_serves_ui_health_and_empty_project_registry(self):
        with urlopen(self.base + "/", timeout=3) as response:
            body = response.read()
            self.assertEqual(response.status, 200)
            self.assertIn(b"Lumos App Lab", body)
            self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
            self.assertIn("default-src 'self'", response.headers.get("Content-Security-Policy", ""))

        status, health, _ = self.request_json("/healthz")
        self.assertEqual(status, 200)
        self.assertEqual(health, {"status": "ok", "service": "lumos-lab-ui"})

        with self.assertRaises(HTTPError) as retired_chat:
            self.request_json("/api/chat", {"messages": [{"role": "user", "content": "Hola"}]}, "POST")
        self.assertEqual(retired_chat.exception.code, 404)
        with self.assertRaises(HTTPError) as retired_provider_status:
            self.request_json("/api/ai/status")
        self.assertEqual(retired_provider_status.exception.code, 404)

        status, projects, headers = self.request_json("/api/projects")
        self.assertEqual(status, 200)
        self.assertEqual(projects, [])
        self.assertEqual(headers.get("Cache-Control"), "no-store")

    def test_project_api_persists_state_events_and_evidence(self):
        project = {
            "project_id": "sample-mobile",
            "name": "Sample Mobile",
            "repository": "owner/sample-mobile",
            "branch": "main",
            "commit_sha": "abcdef1",
            "contract_version": 1,
            "adapter_id": "kotlin-compose",
            "status": "active",
            "current_task": "Implement screen",
            "next_action": "Add persistence",
        }
        status, created, _ = self.request_json("/api/projects", project, "POST")
        self.assertEqual(status, 201)
        self.assertEqual(created["revision"], 1)

        status, updated, _ = self.request_json(
            "/api/projects/sample-mobile",
            {"expected_revision": 1, "changes": {"status": "blocked", "next_action": "Review adapter"}},
            "PATCH",
        )
        self.assertEqual(status, 200)
        self.assertEqual(updated["revision"], 2)
        self.assertEqual(updated["status"], "blocked")

        status, event, _ = self.request_json(
            "/api/projects/sample-mobile/events",
            {"event_type": "root_cause", "payload": {"layer": "adapter", "finding": "generator missing"}},
            "POST",
        )
        self.assertEqual(status, 201)
        self.assertGreater(event["event_id"], 0)

        status, evidence, _ = self.request_json(
            "/api/projects/sample-mobile/evidence",
            {
                "kind": "build",
                "status": "success",
                "source_commit": "abcdef1",
                "environment": "CI",
                "toolchain": {"java": "17"},
                "artifact_sha256": "b" * 64,
                "details": {"task": "assembleDebug"},
            },
            "POST",
        )
        self.assertEqual(status, 201)
        self.assertGreater(evidence["evidence_id"], 0)

        status, resumed, _ = self.request_json("/api/projects/sample-mobile")
        self.assertEqual(status, 200)
        self.assertEqual(resumed["project"]["status"], "blocked")
        self.assertEqual(len(resumed["events"]), 4)
        self.assertEqual(len(resumed["evidence"]), 1)

        status, activity, _ = self.request_json("/api/activity")
        self.assertEqual(status, 200)
        self.assertEqual(len(activity), 5)
        self.assertTrue(all(item["project_id"] == "sample-mobile" for item in activity))

    def test_contract_registration_api_resolves_adapters_and_persists_events(self):
        field_notes = json.loads(
            (ROOT / "examples" / "simple-field-notes.project.json").read_text(encoding="utf-8")
        )
        status, notes_state, _ = self.request_json(
            "/api/projects/register", field_notes, "POST"
        )
        self.assertEqual(status, 201)
        self.assertEqual(notes_state["project"]["project_id"], "field-notes")
        self.assertEqual(notes_state["project"]["adapter_id"], "python-webview")
        self.assertEqual(notes_state["project"]["status"], "planning")
        self.assertEqual(
            [event["event_type"] for event in notes_state["events"]],
            ["project_created", "contract_registered"],
        )

        hello_lumos = json.loads(
            (ROOT / "examples" / "hello-lumos.project.json").read_text(encoding="utf-8")
        )
        status, hello_state, _ = self.request_json(
            "/api/projects/register", hello_lumos, "POST"
        )
        self.assertEqual(status, 201)
        self.assertEqual(hello_state["project"]["project_id"], "hello-lumos")
        self.assertEqual(hello_state["project"]["adapter_id"], "python-webview-starter")
        self.assertEqual(hello_state["project"]["status"], "planning")

        whatsapp_bulk = json.loads(
            (ROOT / "examples" / "whatsapp-bulk.project.json").read_text(encoding="utf-8")
        )
        status, wbs_state, _ = self.request_json(
            "/api/projects/register", whatsapp_bulk, "POST"
        )
        self.assertEqual(status, 201)
        self.assertEqual(wbs_state["project"]["project_id"], "whatsapp-bulk")
        self.assertEqual(wbs_state["project"]["adapter_id"], "kotlin-compose")
        self.assertEqual(wbs_state["project"]["status"], "blocked")
        self.assertTrue(wbs_state["project"]["known_failures"])

        with self.assertRaises(HTTPError) as duplicate:
            self.request_json("/api/projects/register", whatsapp_bulk, "POST")
        self.assertEqual(duplicate.exception.code, 409)

        with self.assertRaises(HTTPError) as invalid:
            self.request_json("/api/projects/register", {"schema_version": 999}, "POST")
        self.assertEqual(invalid.exception.code, 400)

    def test_api_rejects_credentials_and_reports_conflicts(self):
        project = {"project_id": "secure-project", "name": "Secure Project"}
        self.request_json("/api/projects", project, "POST")
        with self.assertRaises(HTTPError) as error:
            self.request_json(
                "/api/projects",
                {"project_id": "leaky-project", "name": "Leaky", "api_key": "never-store"},
                "POST",
            )
        self.assertEqual(error.exception.code, 400)

        with self.assertRaises(HTTPError) as error:
            self.request_json(
                "/api/projects/secure-project",
                {"expected_revision": 99, "changes": {"status": "active"}},
                "PATCH",
            )
        self.assertEqual(error.exception.code, 409)

        with self.assertRaises(HTTPError) as error:
            self.request_json("/api/projects/not-found")
        self.assertEqual(error.exception.code, 404)

    def test_server_rejects_dns_rebinding_style_host_header(self):
        connection = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        connection.putrequest("GET", "/api/projects", skip_host=True)
        connection.putheader("Host", "attacker.example")
        connection.endheaders()
        response = connection.getresponse()
        self.assertEqual(response.status, 421)
        connection.close()

    def test_server_refuses_non_loopback_binding(self):
        with self.assertRaisesRegex(ValueError, "loopback only"):
            server_module.make_server(host="0.0.0.0", port=0)


if __name__ == "__main__":
    unittest.main()
