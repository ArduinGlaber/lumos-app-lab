"""Authentication and CRUD tests for the Android loopback API."""
import base64
import json
import sys
import tempfile
import threading
import unittest
from http.server import ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

PYTHON_DIR = (
    Path(__file__).resolve().parents[1]
    / "template"
    / "app"
    / "src"
    / "main"
    / "python"
)
RUNTIME_DIR = Path(__file__).resolve().parents[1] / "runtime"
sys.path.insert(0, str(RUNTIME_DIR))
sys.path.insert(0, str(PYTHON_DIR))
from server import create_handler, start_server, stop_server  # noqa: E402

TOKEN = "a" * 64
WRONG_TOKEN = "b" * 64


class LoopbackApiAuthTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.web_dir = Path(self.temp_dir.name) / "web"
        self.web_dir.mkdir()
        (self.web_dir / "index.html").write_text("<html>Field Notes</html>", encoding="utf-8")
        self.auth_state = {"token": TOKEN}
        self.server = ThreadingHTTPServer(
            ("127.0.0.1", 0), create_handler(self.temp_dir.name, self.auth_state, self.web_dir)
        )
        self.server.daemon_threads = True
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        self.base = f"http://127.0.0.1:{self.server.server_port}"

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join(timeout=5)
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
                self.assertEqual(headers.get("WWW-Authenticate"), "Bearer")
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


    def test_activity_session_rotation_and_idempotent_server_shutdown(self):
        base = start_server(self.temp_dir.name, TOKEN)
        self.assertEqual(base, "http://127.0.0.1:8765/")

        with urlopen(Request(base + "api/notes", headers={"Authorization": f"Bearer {TOKEN}"}), timeout=5) as response:
            self.assertEqual(response.status, 200)

        # A newer Activity session takes ownership; a stale Activity cannot stop it.
        self.assertEqual(start_server(self.temp_dir.name, WRONG_TOKEN), base)
        self.assertFalse(stop_server(TOKEN))
        with self.assertRaises(HTTPError) as unauthorized:
            urlopen(Request(base + "api/notes", headers={"Authorization": f"Bearer {TOKEN}"}), timeout=5)
        self.assertEqual(unauthorized.exception.code, 401)

        with urlopen(Request(base + "api/notes", headers={"Authorization": f"Bearer {WRONG_TOKEN}"}), timeout=5) as response:
            self.assertEqual(response.status, 200)

        self.assertTrue(stop_server(WRONG_TOKEN))
        self.assertFalse(stop_server(WRONG_TOKEN))
        with self.assertRaises(URLError):
            urlopen(base, timeout=2)


    def test_photo_upload_requires_auth_and_note_delete_removes_private_file(self):
        status, _, body = self.request(
            "/api/notes", "POST", {"title": "Photo note"}, TOKEN
        )
        self.assertEqual(status, 201)
        note_id = json.loads(body)["id"]
        png_bytes = b"\x89PNG\r\n\x1a\n" + b"test-image-payload"
        payload = {
            "mime_type": "image/png",
            "data": base64.b64encode(png_bytes).decode("ascii"),
        }

        status, _, _ = self.request(
            f"/api/notes/{note_id}/photos", "POST", payload
        )
        self.assertEqual(status, 401)
        status, _, body = self.request(
            f"/api/notes/{note_id}/photos", "POST", payload, TOKEN
        )
        self.assertEqual(status, 201)
        photo = json.loads(body)
        photo_id = photo["id"]

        status, _, body = self.request("/api/notes", token=TOKEN)
        note = json.loads(body)[0]
        self.assertEqual(note["photos"][0]["id"], photo_id)

        status, _, _ = self.request(f"/api/photos/{photo_id}")
        self.assertEqual(status, 401)
        status, headers, body = self.request(f"/api/photos/{photo_id}", token=TOKEN)
        self.assertEqual(status, 200)
        self.assertEqual(headers.get("Content-Type"), "image/png")
        self.assertEqual(body, png_bytes)

        photo_dir = Path(self.temp_dir.name) / "photos"
        self.assertEqual(len(list(photo_dir.iterdir())), 1)
        status, _, body = self.request(
            f"/api/notes/{note_id}", "DELETE", token=TOKEN
        )
        self.assertTrue(json.loads(body)["deleted"])
        self.assertEqual(list(photo_dir.iterdir()), [])
        status, _, body = self.request("/api/notes", token=TOKEN)
        self.assertEqual(json.loads(body), [])
        status, _, _ = self.request(f"/api/photos/{photo_id}", token=TOKEN)
        self.assertEqual(status, 404)

    def test_photo_upload_rejects_mime_mismatch_and_invalid_base64(self):
        status, _, body = self.request(
            "/api/notes", "POST", {"title": "Invalid photo"}, TOKEN
        )
        note_id = json.loads(body)["id"]
        invalid_payloads = [
            {"mime_type": "image/png", "data": base64.b64encode(b"not a png").decode("ascii")},
            {"mime_type": "image/svg+xml", "data": "PHN2Zz4="},
            {"mime_type": "image/jpeg", "data": "%%%"},
        ]
        for payload in invalid_payloads:
            with self.subTest(payload=payload["mime_type"]):
                status, _, body = self.request(
                    f"/api/notes/{note_id}/photos", "POST", payload, TOKEN
                )
                self.assertEqual(status, 400)
        status, _, body = self.request("/api/notes", token=TOKEN)
        self.assertEqual(json.loads(body)[0]["photos"], [])


if __name__ == "__main__":
    unittest.main()
