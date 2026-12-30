from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REPO = ROOT.parent
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ENGINE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


panel = _load("generate_panel")


class PanelTests(unittest.TestCase):
    def test_panel_data_from_examples_and_registry(self):
        data = panel.build_panel_data(REPO)
        self.assertEqual(data["panel_version"], 1)
        ids = {p["id"] for p in data["projects"]}
        self.assertIn("inventory-catalog-flutter", ids)
        flutter = next(p for p in data["projects"]
                       if p["id"] == "inventory-catalog-flutter")
        self.assertEqual(flutter["display_name"], "Stock Claro")
        self.assertTrue(flutter["icon"].startswith("#"))
        adapter_ids = {a["id"] for a in data["adapters"]}
        self.assertIn("flutter", adapter_ids)
        self.assertIn("github.com/ArduinGlaber/lumos-app-lab",
                      data["links"]["repository"])
        serialized = json.dumps(data).lower()
        self.assertNotIn("token", serialized)
        self.assertNotIn("secret", serialized)

    def test_write_panel_json(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "panel.json"
            panel.write_panel(REPO, out)
            data = json.loads(out.read_text())
            self.assertTrue(data["projects"])
            self.assertLess(out.stat().st_size, 64_000)

    def test_panel_static_files_lightweight_pwa(self):
        panel_dir = REPO / "panel"
        for name in ("index.html", "style.css", "app.js",
                     "manifest.webmanifest", "sw.js", "panel.json",
                     "icons/icon-192.png", "icons/icon-512.png",
                     "favicon.png"):
            self.assertTrue((panel_dir / name).exists(), name)
        manifest = json.loads((panel_dir / "manifest.webmanifest").read_text())
        self.assertEqual(manifest["display"], "standalone")
        total = sum(p.stat().st_size for p in panel_dir.rglob("*") if p.is_file())
        self.assertLess(total, 300_000)
        html = (panel_dir / "index.html").read_text()
        self.assertIn("manifest.webmanifest", html)
        self.assertNotIn("ghp_", html + (panel_dir / "app.js").read_text())

    def test_pages_workflow_local_only_minimal_permissions(self):
        workflow = (REPO / ".github" / "workflows" / "panel-pages.yml").read_text()
        self.assertIn("pages: write", workflow)
        self.assertIn("id-token: write", workflow)
        self.assertIn("panel", workflow)
        self.assertIn("público", workflow)


if __name__ == "__main__":
    unittest.main()
