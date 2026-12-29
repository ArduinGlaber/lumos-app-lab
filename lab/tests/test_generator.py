from __future__ import annotations
import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))
SPEC = importlib.util.spec_from_file_location("generate_web_python", ENGINE / "generate_web_python.py")
generator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(generator)

class GeneratorTests(unittest.TestCase):
    def test_generator_refuses_non_web_python_adapter(self):
        contract = {"brief": {"user_goal": "Create local field notes"}, "requirements": [{"description": "Create and edit notes"}], "target": {"stack": "python-kivy", "backend": "python", "frontend": "kivy"}}
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "supports only"):
                generator.generate(contract, Path(temp) / "output")

    def test_generator_refuses_unrelated_application_domain(self):
        contract = {"brief": {"user_goal": "Create a calculator"}, "requirements": [{"description": "Add two numbers"}], "target": {"stack": "auto", "backend": "python", "frontend": "html-css-js"}}
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "local note-taking"):
                generator.generate(contract, Path(temp) / "output")

    def test_generated_frontend_waits_for_android_token_and_authenticates_api_calls(self):
        contract = {
            "project": {"id": "test-notes", "name": "Test Notes"},
            "brief": {"user_goal": "Create local field notes"},
            "requirements": [{"id": "notes", "description": "Create and edit notes"}],
            "target": {"stack": "auto", "backend": "python", "frontend": "html-css-js"},
        }
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "output"
            generator.generate(contract, output)
            frontend = (output / "web" / "app.js").read_text()
            self.assertIn("lumos-auth-token", frontend)
            self.assertIn("window.__lumosAuthReady=true", frontend.replace(" ", ""))
            self.assertIn("Authorization:'Bearer '+authToken", frontend)
            self.assertIn("location.port==='8765'", frontend)
            self.assertIn('id="photos"', (output / "web" / "index.html").read_text())
            self.assertIn('id="choose-photos"', (output / "web" / "index.html").read_text())
            self.assertIn('id="camera-photo"', (output / "web" / "index.html").read_text())
            self.assertIn('capture="environment"', (output / "web" / "index.html").read_text())
            self.assertIn("take-photo", frontend)
            self.assertIn("choose-photos", frontend)
            self.assertIn("/api/photos/", frontend)
            report = __import__("json").loads((output / "generation-report.json").read_text())
            self.assertEqual(report["status"], "vertical_slice_generated")
            self.assertNotIn("PHOTO-ATTACH", [item["id"] for item in report["deferred_requirements"]])

    def test_generator_requires_python_and_web_frontend(self):
        contract = {"brief": {"user_goal": "Create local field notes"}, "requirements": [{"description": "Create and edit notes"}], "target": {"stack": "auto", "backend": "none", "frontend": "html-css-js"}}
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaisesRegex(ValueError, "requires Python"):
                generator.generate(contract, Path(temp) / "output")

    def _notes_contract(self, name="Test Notes"):
        return {
            "project": {"id": "test-notes", "name": name},
            "brief": {"user_goal": "Create local field notes"},
            "requirements": [{"id": "notes", "description": "Create and edit notes"}],
            "target": {"stack": "auto", "backend": "python", "frontend": "html-css-js"},
        }

    def test_project_name_is_escaped_in_generated_html(self):
        hostile = "</title><script>alert(1)</script>"
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "output"
            generator.generate(self._notes_contract(hostile), output)
            html = (output / "web" / "index.html").read_text()
            self.assertNotIn(hostile, html)
            self.assertIn("&lt;/title&gt;", html)

    def test_generated_server_refuses_non_loopback_host(self):
        with tempfile.TemporaryDirectory() as temp:
            output = Path(temp) / "output"
            generator.generate(self._notes_contract(), output)
            env = {**os.environ, "APP_HOST": "0.0.0.0", "APP_PORT": "0"}
            try:
                result = subprocess.run(
                    [sys.executable, str(output / "app.py")],
                    env=env, capture_output=True, text=True, timeout=5,
                )
            except subprocess.TimeoutExpired:
                self.fail("generated server started on a non-loopback host without authentication")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("loopback", (result.stderr + result.stdout).lower())


if __name__ == "__main__":
    unittest.main()
