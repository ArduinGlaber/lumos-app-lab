from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))
SPEC = importlib.util.spec_from_file_location(
    "generate_webview_starter", ENGINE / "generate_webview_starter.py"
)
generator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(generator)
CONTRACT = ROOT / "examples" / "hello-lumos.project.json"


class WebViewStarterGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.output = Path(self.temp.name) / "generated"

    def tearDown(self):
        self.temp.cleanup()

    def test_generates_domain_neutral_scaffold_and_report(self):
        report = generator.generate(CONTRACT, self.output)
        self.assertEqual(report["status"], "starter_scaffold_generated")
        self.assertEqual(report["adapter_id"], "python-webview-starter")
        self.assertTrue((self.output / "server.py").is_file())
        self.assertTrue((self.output / "project.json").is_file())
        self.assertTrue((self.output / "generation-report.json").is_file())
        self.assertTrue((self.output / "web" / "index.html").is_file())
        self.assertTrue((self.output / "web" / "style.css").is_file())
        self.assertTrue((self.output / "web" / "app.js").is_file())

        server_source = (self.output / "server.py").read_text(encoding="utf-8")
        compile(server_source, str(self.output / "server.py"), "exec")
        self.assertIn("loopback_host", server_source)
        self.assertIn("/api/health", server_source)
        self.assertNotIn("CREATE TABLE notes", server_source)
        html = (self.output / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("Hello Lumos", html)
        self.assertIn("Project goal", html)
        script = (self.output / "web" / "app.js").read_text(encoding="utf-8")
        self.assertIn("lumos-auth-token", script)
        self.assertIn("/api/health", script)

        saved = json.loads((self.output / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["project"]["id"], "hello-lumos")

    def test_html_escapes_contract_text(self):
        project = json.loads(CONTRACT.read_text(encoding="utf-8"))
        project["project"]["name"] = "Hello <script>alert(1)</script>"
        project.setdefault("design", {})["display_name"] = project["project"]["name"]
        source = Path(self.temp.name) / "escaped.json"
        source.write_text(json.dumps(project), encoding="utf-8")
        generator.generate(source, self.output)
        html = (self.output / "web" / "index.html").read_text(encoding="utf-8")
        self.assertIn("&lt;script&gt;", html)
        self.assertNotIn("<script>alert(1)</script>", html)

    def test_generates_for_an_unrelated_application_domain(self):
        project = json.loads(CONTRACT.read_text(encoding="utf-8"))
        project["project"]["id"] = "inventory-manager"
        project["project"]["name"] = "Inventory Manager"
        project["project"]["domain"] = "inventory"
        project["brief"]["user_goal"] = "Create an inventory management application."
        source = Path(self.temp.name) / "inventory.json"
        source.write_text(json.dumps(project), encoding="utf-8")
        report = generator.generate(source, self.output)
        self.assertEqual(report["adapter_id"], "python-webview-starter")
        self.assertEqual(report["project_id"], "inventory-manager")
        saved = json.loads((self.output / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["project"]["domain"], "inventory")

    def test_rejects_non_empty_output_directory(self):
        self.output.mkdir()
        (self.output / "keep.txt").write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "not empty"):
            generator.generate(CONTRACT, self.output)
        self.assertEqual((self.output / "keep.txt").read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
