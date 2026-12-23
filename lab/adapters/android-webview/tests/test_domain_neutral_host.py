"""Tests proving the generic WebView host has no notes-domain assumptions."""
import json
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

RUNTIME = Path(__file__).resolve().parents[1] / "runtime"
import sys
sys.path.insert(0, str(RUNTIME))
from loopback_host import ApiResponse, create_handler  # noqa: E402

TOKEN = "a" * 64
WRONG = "b" * 64


class DomainNeutralHostTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.web = Path(self.temp.name) / "web"
        self.web.mkdir()
        (self.web / "index.html").write_text("<h1>Hello Lumos</h1>", encoding="utf-8")
        (self.web / "app.js").write_text("window.appReady = true;", encoding="utf-8")
        self.state = {"token": TOKEN}
        self.calls = []

        def dispatch(method, path, query, payload):
            self.calls.append((method, path, query, payload))
            if path == "/api/health" and method == "GET":
                return 200, {"ok": True, "application": "hello"}
            if path == "/api/echo" and method == "POST":
                return 201, {"echo": payload}
            if path == "/api/binary" and method == "GET":
                return ApiResponse(200, b"\x00\x01", "application/octet-stream")
            return 404, {"error": "Not found"}

        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0),
            create_handler(self.web, self.state, dispatch),
        )
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        self.temp.cleanup()

    def request(self, path, method="GET", payload=None, token=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {}
        if data is not None:
            headers["Content-Type"] = "application/json"
        if token is not None:
            headers["Authorization"] = "Bearer " + token
        req = Request(self.base + path, data=data, method=method, headers=headers)
        try:
            with urlopen(req, timeout=5) as response:
                return response.status, response.headers, response.read()
        except HTTPError as error:
            return error.code, error.headers, error.read()

    def test_static_assets_are_public_and_api_requires_bearer_auth(self):
        status, _, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Hello Lumos", body)
        status, _, body = self.request("/app.js")
        self.assertEqual(status, 200)
        self.assertIn(b"appReady", body)

        for path, method, payload in [
            ("/api/health", "GET", None),
            ("/api/echo", "POST", {"value": 1}),
            ("/api/echo", "POST", {"value": 1}),
        ]:
            status, headers, _ = self.request(
                path, method, payload, token=WRONG if payload is not None else None
            )
            self.assertEqual(status, 401)
            self.assertEqual(headers.get("Cache-Control"), "no-store")
            self.assertEqual(headers.get("WWW-Authenticate"), "Bearer")

    def test_domain_dispatcher_receives_method_path_query_and_json(self):
        status, _, body = self.request("/api/health?probe=ci", token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), {"ok": True, "application": "hello"})
        self.assertEqual(self.calls[-1][0:3], ("GET", "/api/health", {"probe": ["ci"]}))

        status, _, body = self.request(
            "/api/echo", "POST", {"message": "independent"}, TOKEN
        )
        self.assertEqual(status, 201)
        self.assertEqual(json.loads(body), {"echo": {"message": "independent"}})
        self.assertEqual(self.calls[-1][3], {"message": "independent"})

    def test_binary_api_response_is_supported(self):
        status, headers, body = self.request("/api/binary", token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "application/octet-stream")
        self.assertEqual(body, b"\x00\x01")

    def test_path_traversal_is_not_served(self):
        outside = Path(self.temp.name) / "secret.txt"
        outside.write_text("private", encoding="utf-8")
        (self.web / "escape.txt").symlink_to(outside)
        status, _, _ = self.request("/escape.txt")
        self.assertEqual(status, 404)

    def test_invalid_json_is_a_client_error(self):
        req = Request(
            self.base + "/api/echo",
            data=b"{bad",
            method="POST",
            headers={"Authorization": "Bearer " + TOKEN, "Content-Type": "application/json"},
        )
        try:
            urlopen(req, timeout=5)
        except HTTPError as error:
            self.assertEqual(error.code, 400)
            self.assertIn(b"valid UTF-8 JSON", error.read())
        else:
            self.fail("Invalid JSON request was accepted")

    def test_revoking_token_immediately_blocks_api(self):
        self.state["token"] = ""
        status, _, _ = self.request("/api/health", token=TOKEN)
        self.assertEqual(status, 401)


if __name__ == "__main__":
    unittest.main()
