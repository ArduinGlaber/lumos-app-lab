from __future__ import annotations

import copy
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
    "generate_python_web_starter", ENGINE / "generate_python_web_starter.py"
)
generator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(generator)
CONTRACT = ROOT / "examples" / "hello-lumos.project.json"


class PythonWebStarterGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.output = Path(self.temp.name) / "generated"
        self.project = json.loads(CONTRACT.read_text(encoding="utf-8"))
        self.project["project"]["id"] = "inventory-web"
        self.project["project"]["name"] = "Inventory Web"
        self.project["project"]["domain"] = "inventory"
        self.project["brief"]["user_goal"] = "Create an inventory management website."
        self.project["target"].update({
            "platform": "web",
            "application_type": "web",
            "stack": "python-web",
            "frontend": "html-css-js",
            "backend": "python",
        })
        self.contract_path = Path(self.temp.name) / "inventory-web.json"
        self.contract_path.write_text(json.dumps(self.project), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_generates_domain_neutral_python_sqlite_web_scaffold(self):
        report = generator.generate(self.contract_path, self.output)
        self.assertEqual(report["adapter_id"], "python-web-starter")
        self.assertEqual(report["status"], "starter_scaffold_generated")
        for relative in (
            "server.py", "project.json", "generation-report.json", "README.md",
            ".gitignore", "web/index.html", "web/style.css", "web/app.js",
        ):
            self.assertTrue((self.output / relative).is_file(), relative)

        source = (self.output / "server.py").read_text(encoding="utf-8")
        compile(source, str(self.output / "server.py"), "exec")
        self.assertIn("sqlite3", source)
        self.assertIn("CREATE TABLE IF NOT EXISTS records", source)
        self.assertIn('("127.0.0.1", port)', source)
        self.assertNotIn("fastapi", source.lower())
        saved = json.loads((self.output / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(saved["project"]["domain"], "inventory")
        self.assertEqual(saved["target"]["platform"], "web")

    def test_html_escapes_user_supplied_project_text(self):
        project = copy.deepcopy(self.project)
        project["project"]["name"] = "Inventory <script>alert(1)</script>"
        project["brief"]["user_goal"] = "Create a site <img src=x onerror=alert(1)>"
        path = Path(self.temp.name) / "escaped.json"
        path.write_text(json.dumps(project), encoding="utf-8")
        html = generator._html_source(project)
        self.assertNotIn("<script>alert(1)</script>", html)
        self.assertNotIn("<img src=x", html)
        self.assertIn("&lt;script&gt;", html)

    def test_rejects_android_contract(self):
        project = copy.deepcopy(self.project)
        project["target"]["platform"] = "android"
        project["target"]["application_type"] = "mobile"
        path = Path(self.temp.name) / "wrong-target.json"
        path.write_text(json.dumps(project), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "platform must be 'web'"):
            generator.generate(path, self.output)

    def test_refuses_non_empty_output_directory(self):
        self.output.mkdir()
        (self.output / "keep.txt").write_text("keep", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "non-empty directory"):
            generator.generate(self.contract_path, self.output)
        self.assertEqual((self.output / "keep.txt").read_text(encoding="utf-8"), "keep")


if __name__ == "__main__":
    unittest.main()
