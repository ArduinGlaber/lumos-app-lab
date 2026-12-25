from __future__ import annotations
import copy
import importlib.util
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

if __name__ == "__main__":
    unittest.main()
