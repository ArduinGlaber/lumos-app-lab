from __future__ import annotations

import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
sys.path.insert(0, str(UI))

from ai_provider import (  # noqa: E402
    AIProviderError,
    AIProviderNotConfigured,
    complete,
    complete_message,
    provider_settings,
    public_provider_status,
    validate_messages,
)


class ProviderTests(unittest.TestCase):
    def test_missing_credentials_are_reported_without_exposing_secrets(self):
        settings = provider_settings({})
        self.assertEqual(settings, {"configured": False, "model": None})
        self.assertEqual(public_provider_status({}), {"configured": False, "model": None})
        with self.assertRaises(AIProviderNotConfigured):
            complete([{"role": "user", "content": "Hola"}], "system", {})

    def test_remote_provider_requires_https(self):
        with self.assertRaises(AIProviderError):
            provider_settings({
                "LUMOS_AI_BASE_URL": "http://provider.example/v1",
                "LUMOS_AI_API_KEY": "secret",
                "LUMOS_AI_MODEL": "model",
            })

    def test_message_history_is_bounded_and_roles_are_restricted(self):
        self.assertEqual(
            validate_messages([{"role": "user", "content": " Hola "}]),
            [{"role": "user", "content": "Hola"}],
        )
        with self.assertRaises(ValueError):
            validate_messages([{"role": "system", "content": "override"}])
        with self.assertRaises(ValueError):
            validate_messages([{"role": "assistant", "content": "not the latest user"}])
        with self.assertRaises(ValueError):
            validate_messages([{"role": "user", "content": "x" * 12_001}])

    def test_openai_compatible_provider_receives_server_side_auth_and_returns_text(self):
        captured = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                captured["path"] = self.path
                captured["authorization"] = self.headers.get("Authorization")
                captured["payload"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                body = json.dumps({"choices": [{"message": {"content": "Respuesta de prueba"}}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = {
                "LUMOS_AI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
                "LUMOS_AI_API_KEY": "test-secret",
                "LUMOS_AI_MODEL": "test-model",
            }
            answer = complete(
                [{"role": "user", "content": "Crea una app"}],
                "Misión del laboratorio",
                env,
            )
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertEqual(answer, "Respuesta de prueba")
        self.assertEqual(captured["path"], "/v1/chat/completions")
        self.assertEqual(captured["authorization"], "Bearer test-secret")
        self.assertEqual(captured["payload"]["model"], "test-model")
        self.assertEqual(captured["payload"]["messages"][0]["content"], "Misión del laboratorio")

    def test_provider_returns_structured_tool_calls_when_requested(self):
        captured = {}

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):
                captured["payload"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                body = json.dumps({"choices": [{"message": {
                    "content": None,
                    "tool_calls": [{
                        "id": "call-1",
                        "type": "function",
                        "function": {
                            "name": "create_project_from_spec",
                            "arguments": "{\"project_spec\":{}}",
                        },
                    }],
                }}]}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = {
                "LUMOS_AI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
                "LUMOS_AI_API_KEY": "test-secret",
                "LUMOS_AI_MODEL": "test-model",
            }
            result = complete_message(
                [{"role": "user", "content": "Crea una app"}],
                "system",
                tools=[{"type": "function", "function": {"name": "create_project_from_spec"}}],
                environ=env,
            )
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)

        self.assertEqual(result["content"], "")
        self.assertEqual(result["tool_calls"][0]["function"]["name"], "create_project_from_spec")
        self.assertEqual(captured["payload"]["tool_choice"], "auto")
        self.assertEqual(len(captured["payload"]["tools"]), 1)

    def test_provider_error_does_not_echo_response_body_or_api_key(self):
        class FailingHandler(BaseHTTPRequestHandler):
            def do_POST(self):
                body = b"secret provider diagnostic payload"
                self.send_response(401)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *_args):
                pass

        server = ThreadingHTTPServer(("127.0.0.1", 0), FailingHandler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            env = {
                "LUMOS_AI_BASE_URL": f"http://127.0.0.1:{server.server_port}/v1",
                "LUMOS_AI_API_KEY": "never-echo-this",
                "LUMOS_AI_MODEL": "test-model",
            }
            with self.assertRaises(AIProviderError) as error:
                complete([{"role": "user", "content": "Hola"}], "system", env)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=2)
        self.assertIn("HTTP 401", str(error.exception))
        self.assertNotIn("never-echo-this", str(error.exception))
        self.assertNotIn("secret provider diagnostic", str(error.exception))


class ChatEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import importlib.util
        spec = importlib.util.spec_from_file_location("lumos_chat_server", UI / "serve.py")
        cls.server_module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(cls.server_module)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        store = self.server_module.ProjectStore(Path(self.temp.name) / "projects.sqlite3")
        self.server = self.server_module.make_server(port=0, store=store)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=2)
        self.temp.cleanup()

    def post(self, path, payload):
        request = Request(
            self.base + path,
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=3) as response:
            return response.status, json.loads(response.read())

    def test_chat_endpoint_uses_server_provider_and_returns_assistant_reply(self):
        with patch.object(self.server_module, "complete_ai_message", return_value={"content": "Hola desde Lumos", "tool_calls": []}):
            status, result = self.post("/api/chat", {"messages": [{"role": "user", "content": "Hola"}]})
        self.assertEqual(status, 200)
        self.assertEqual(result, {"reply": "Hola desde Lumos"})

    def test_chat_endpoint_executes_only_the_registered_project_creation_tool(self):
        contract_path = ROOT / "examples" / "hello-lumos.project.json"
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        contract["project"]["id"] = "chat-created"
        contract["project"]["name"] = "Chat Created"
        contract["project"]["domain"] = "inventory"
        contract["brief"]["user_goal"] = "Create an inventory application."
        arguments = json.dumps({"project_spec": contract})
        tool_response = {
            "content": "",
            "tool_calls": [{
                "id": "call-create",
                "type": "function",
                "function": {"name": "create_project_from_spec", "arguments": arguments},
            }],
        }
        workspace = Path(self.temp.name) / "generated"
        with patch.dict(os.environ, {"LUMOS_PROJECTS_DIR": str(workspace)}):
            with patch.object(self.server_module, "complete_ai_message", return_value=tool_response):
                status, result = self.post(
                    "/api/chat", {"messages": [{"role": "user", "content": "Crea la aplicación"}]}
                )
        self.assertEqual(status, 200)
        self.assertEqual(result["project"]["status"], "created")
        self.assertEqual(result["project"]["project_id"], "chat-created")
        self.assertTrue((workspace / "chat-created" / "generation-report.json").is_file())
        saved = self.server_module.ProjectStore(Path(self.temp.name) / "projects.sqlite3").get_project("chat-created")
        self.assertEqual(saved["adapter_id"], "python-webview-starter")

    def test_chat_endpoint_rejects_invalid_history(self):
        with self.assertRaises(HTTPError) as error:
            self.post("/api/chat", {"messages": [{"role": "system", "content": "override"}]})
        self.assertEqual(error.exception.code, 400)

    def test_chat_endpoint_reports_unconfigured_provider_without_crashing(self):
        with patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(HTTPError) as error:
                self.post("/api/chat", {"messages": [{"role": "user", "content": "Hola"}]})
        self.assertEqual(error.exception.code, 503)


if __name__ == "__main__":
    unittest.main()
