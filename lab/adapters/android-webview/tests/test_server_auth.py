"""Authentication and CRUD tests for the Android loopback API."""
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen

PYTHON_DIR = (
    Path(__file__).resolve().parents[1]
    / "template"
    / "app"
    / "src"
    / "main"
    / "python"
)
sys.path.insert(0, str(PYTHON_DIR))
from server import create_handler  # noqa: E402

TOKEN = "a" * 64
WRONG_TOKEN = "b" * 64


class LoopbackApiAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        web_dir = PYTHON_DIR / "web"
        web_dir.mkdir(exist_ok=True)
        self.index_path = web_dir / "index.html"
        self.had_index = self.index_path.exists()
        self.old_index = self.index_path.read_bytes() if self.had_index else None
        self.index_path.write_text("<html>Field Notes</html>", encoding="utf-8")
        self.auth_state = {"token": TOKEN}
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), create_handler(self.temp_dir.name, self.auth_state)
        )
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
        if self.had_index:
            self.index_path.write_bytes(self.old_index)
        else:
            self.index_path.unlink(missing_ok=True)
        self.temp_dir.cleanup()

    def request(self, path, method="GET", payload=None, token=None):
        data = None if payload is None else json.dumps(payload).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        request = Request(
            self.base + path, data=data, method=method, headers=headers
        )
        try:
            with urlopen(request, timeout=5) as response:
                return response.status, response.headers, response.read()
        except HTTPError as error:
            return error.code, error.headers, error.read()

    def test_static_frontend_remains_available_without_token(self):
        status, _, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Field Notes", body)

    def test_all_crud_methods_reject_missing_and_wrong_tokens(self):
        cases = [
            ("/api/notes", "GET", None),
            ("/api/notes?q=secret", "GET", None),
            ("/api/notes", "POST", {"title": "No access"}),
            ("/api/notes/1", "PUT", {"title": "No access"}),
            ("/api/notes/1", "DELETE", None),
        ]
        for path, method, payload in cases:
            with self.subTest(path=path, method=method, token="missing"):
                status, headers, _ = self.request(path, method, payload)
                self.assertEqual(status, 401)
                self.assertEqual(headers.get("Cache-Control"), "no-store")
            with self.subTest(path=path, method=method, token="wrong"):
                status, _, _ = self.request(path, method, payload, WRONG_TOKEN)
                self.assertEqual(status, 401)

        status, _, body = self.request("/api/notes", token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body), [])

    def test_valid_token_can_complete_crud(self):
        status, _, body = self.request(
            "/api/notes", "POST", {"title": "Trip", "body": "North trail"}, TOKEN
        )
        self.assertEqual(status, 201)
        note_id = json.loads(body)["id"]

        status, _, body = self.request("/api/notes?q=trail", token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)[0]["id"], note_id)

        status, _, body = self.request(
            f"/api/notes/{note_id}",
            "PUT",
            {"title": "Edited trip", "body": "South trail"},
            TOKEN,
        )
        self.assertEqual(status, 200)
        self.assertEqual(json.loads(body)["title"], "Edited trip")

        status, _, body = self.request(
            f"/api/notes/{note_id}", "DELETE", token=TOKEN
        )
        self.assertEqual(status, 200)
        self.assertTrue(json.loads(body)["deleted"])


if __name__ == "__main__":
    unittest.main()
