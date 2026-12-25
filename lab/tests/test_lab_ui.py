from __future__ import annotations
import importlib.util
import json
import threading
import unittest
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
UI = ROOT / "ui"
SPEC = importlib.util.spec_from_file_location("lab_ui_serve", UI / "serve.py")
server_module = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(server_module)

class LabUITests(unittest.TestCase):
    def test_ui_assets_keep_the_three_approved_sections(self):
        html = (UI / "index.html").read_text(encoding="utf-8")
        css = (UI / "styles.css").read_text(encoding="utf-8")
        js = (UI / "app.js").read_text(encoding="utf-8")
        for section in ('data-screen="chat"', 'data-screen="projects"', 'data-screen="activity"'):
            self.assertIn(section, html)
        for nav in ('data-nav="chat"', 'data-nav="projects"', 'data-nav="activity"'):
            self.assertIn(nav, html)
        self.assertIn("prefers-reduced-motion", css)
        self.assertIn("sessionStorage", js)
        self.assertIn("lumos-ui-drafts", js)
        self.assertIn("todavía no se envía", html)

    def test_local_server_serves_ui_health_and_explicit_api_boundary(self):
        server = server_module.make_server(port=0)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with urlopen(base + "/", timeout=3) as response:
                body = response.read().decode()
                self.assertEqual(response.status, 200)
                self.assertIn("Lumos App Lab", body)
                self.assertEqual(response.headers.get("X-Content-Type-Options"), "nosniff")
                self.assertIn("default-src 'self'", response.headers.get("Content-Security-Policy", ""))
            with urlopen(base + "/healthz", timeout=3) as response:
                health = json.loads(response.read())
                self.assertEqual(health["status"], "ok")
                self.assertEqual(health["service"], "lumos-lab-ui")
            with self.assertRaises(HTTPError) as error:
                urlopen(base + "/api/projects", timeout=3)
            self.assertEqual(error.exception.code, 404)
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

if __name__ == "__main__":
    unittest.main()
