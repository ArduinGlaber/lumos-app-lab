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


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ENGINE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


generator = _load("generate_flutter")
validate_project = _load("validate_project")
EXAMPLE = ROOT / "examples" / "inventory-catalog-flutter.project.json"


class FlutterGeneratorTests(unittest.TestCase):
    def test_resolution_and_generation(self):
        project = json.loads(EXAMPLE.read_text())
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "flutter")
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "app"
            report = generator.generate(EXAMPLE, out)
            self.assertEqual(report["status"], "flutter_application_generated")
            self.assertEqual(report["platforms"], ["android", "web"])
            self.assertTrue(any("iOS" in item for item in report["not_implemented"]))
            main = (out / "lib" / "main.dart").read_text()
            self.assertIn("product", main)
            self.assertIn("SharedPreferences", main)
            pubspec = (out / "pubspec.yaml").read_text()
            self.assertIn("shared_preferences: 2.5.6", pubspec)
            self.assertTrue((out / "analysis_options.yaml").exists())

    def test_non_flutter_contract_is_refused(self):
        contract = json.loads((ROOT / "examples" / "inventory-catalog-android.project.json").read_text())
        with tempfile.TemporaryDirectory() as temp:
            order = Path(temp) / "order.json"
            order.write_text(json.dumps(contract))
            with self.assertRaisesRegex(ValueError, "Flutter generator"):
                generator.generate(order, Path(temp) / "out")


if __name__ == "__main__":
    unittest.main()
