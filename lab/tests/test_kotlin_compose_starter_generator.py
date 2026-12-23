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
    "generate_kotlin_compose_starter", ENGINE / "generate_kotlin_compose_starter.py"
)
generator = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(generator)
CONTRACT = ROOT / "examples" / "generic-kotlin-compose.project.json"


class KotlinComposeStarterGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.output = Path(self.temp.name) / "generated"
        self.project = json.loads(CONTRACT.read_text(encoding="utf-8"))
        self.contract_path = Path(self.temp.name) / "project.json"
        self.contract_path.write_text(json.dumps(self.project), encoding="utf-8")

    def tearDown(self):
        self.temp.cleanup()

    def test_generates_domain_neutral_native_compose_project(self):
        report = generator.generate(self.contract_path, self.output)
        self.assertEqual(report["adapter_id"], "kotlin-compose")
        self.assertEqual(report["status"], "starter_scaffold_generated")
        for relative in (
            "settings.gradle.kts",
            "build.gradle.kts",
            "gradle.properties",
            "app/build.gradle.kts",
            "app/src/main/AndroidManifest.xml",
            "app/src/main/res/values/strings.xml",
            "app/src/main/java/org/lumos/generated/genericnativeandroid/MainActivity.kt",
            "project.json",
            "generation-report.json",
            ".gitignore",
        ):
            self.assertTrue((self.output / relative).is_file(), relative)

        source = (self.output / "app/src/main/java/org/lumos/generated/genericnativeandroid/MainActivity.kt").read_text(encoding="utf-8")
        self.assertIn("ComponentActivity", source)
        self.assertIn("MaterialTheme", source)
        self.assertIn("rememberSaveable", source)
        self.assertIn("inventory", source)
        self.assertNotIn("Field Notes", source)
        self.assertNotIn("WhatsApp", source)
        self.assertIn('compileSdk = 37', (self.output / "app/build.gradle.kts").read_text(encoding="utf-8"))

    def test_user_text_cannot_trigger_kotlin_string_interpolation(self):
        project = copy.deepcopy(self.project)
        project["project"]["name"] = "$HOME Inventory"
        project["brief"]["user_goal"] = "Track $amount and $value."
        source = generator._kotlin_source(project, generator._package_name(project["project"]["id"]))
        self.assertIn(r"\$HOME", source)
        self.assertIn(r"\$amount", source)
        self.assertIn(r"\$value", source)

    def test_package_name_is_safe_for_slug_ids(self):
        self.assertEqual(generator._package_name("123-native-app"), "org.lumos.generated.p123nativeapp")

    def test_rejects_non_native_target(self):
        project = copy.deepcopy(self.project)
        project["target"]["stack"] = "python-web"
        path = Path(self.temp.name) / "wrong-stack.json"
        path.write_text(json.dumps(project), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "stack must be 'kotlin-compose'"):
            generator.generate(path, self.output)

    def test_refuses_non_empty_output_directory(self):
        self.output.mkdir()
        marker = self.output / "keep.txt"
        marker.write_text("preserve", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "non-empty directory"):
            generator.generate(self.contract_path, self.output)
        self.assertEqual(marker.read_text(encoding="utf-8"), "preserve")


if __name__ == "__main__":
    unittest.main()
