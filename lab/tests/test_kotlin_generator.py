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


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ENGINE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


generator = _load("generate_kotlin")
validate_project = _load("validate_project")
spi = _load("adapter_spi")
EXAMPLE = ROOT / "examples" / "notes-contacts-kotlin.project.json"


class KotlinGeneratorTests(unittest.TestCase):
    def test_registry_and_resolution(self):
        registry = validate_project.load_adapter_registry()
        adapter = next(item for item in registry["adapters"]
                       if item["id"] == "kotlin-native")
        self.assertEqual(adapter["status"], "implemented")
        self.assertEqual(adapter["platforms"], ["android"])
        self.assertEqual(adapter["domains"], ["*"])
        self.assertEqual(adapter["generator"], "lab/engine/generate_kotlin.py")
        self.assertTrue(spi.get_adapter("kotlin-native").implemented)
        project = json.loads(EXAMPLE.read_text())
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "kotlin-native")
        self.assertTrue(plan["source_generation_ready"])

    def test_generation_emits_compilable_project_shape(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "app"
            report = generator.generate(EXAMPLE, out)
            self.assertEqual(report["status"], "kotlin_application_generated")
            self.assertEqual(report["adapter_id"], "kotlin-native")
            self.assertEqual(report["platforms"], ["android"])
            self.assertEqual(report["entities"], ["note", "contact"])
            self.assertEqual(report["versions"]["agp"], generator.AGP_VERSION)
            self.assertEqual(report["versions"]["kotlin"],
                             generator.KOTLIN_VERSION)
            for relative in (
                "settings.gradle.kts", "build.gradle.kts", "gradle.properties",
                "gradle/wrapper/gradle-wrapper.properties",
                "app/build.gradle.kts", "app/proguard-rules.pro",
                "app/src/main/AndroidManifest.xml", "README.md",
                "generation-report.json", "identity.json", "project.json",
                "assets/icon/icon-512.png", "assets/icon/icon.svg",
                "app/src/main/res/mipmap-anydpi-v26/ic_launcher.xml",
                "app/src/main/res/mipmap-xxxhdpi/ic_launcher.png",
            ):
                self.assertTrue((out / relative).exists(), relative)
            root_build = (out / "build.gradle.kts").read_text()
            self.assertIn(f'version "{generator.AGP_VERSION}"', root_build)
            self.assertIn("org.jetbrains.kotlin.plugin.compose", root_build)
            app_build = (out / "app" / "build.gradle.kts").read_text()
            self.assertIn("isMinifyEnabled = true", app_build)
            self.assertIn("isShrinkResources = true", app_build)
            self.assertIn('getOrElse("arm64-v8a")', app_build)
            self.assertIn("compose-bom:" + generator.COMPOSE_BOM_VERSION,
                          app_build)
            manifest = (out / "app/src/main/AndroidManifest.xml").read_text()
            self.assertIn('android:icon="@mipmap/ic_launcher"', manifest)
            self.assertIn("Notas Nativas", manifest)
            main = next(out.rglob("MainActivity.kt")).read_text()
            self.assertIn('const val COLOR_MODE = "dark"', main)
            self.assertIn("darkColorScheme", main)
            self.assertIn("note", main)
            self.assertIn("contact", main)
            self.assertIn("SharedPreferences", main)
            self.assertTrue(
                any("production release signing" in item
                    for item in report["not_implemented"]))

    def test_color_mode_is_configurable_from_contract(self):
        contract = json.loads(EXAMPLE.read_text())
        contract["design"]["color_mode"] = "light"
        with tempfile.TemporaryDirectory() as temp:
            order = Path(temp) / "order.json"
            order.write_text(json.dumps(contract))
            out = Path(temp) / "out"
            generator.generate(order, out)
            main = next(out.rglob("MainActivity.kt")).read_text()
            self.assertIn('const val COLOR_MODE = "light"', main)

    def test_contract_without_data_model_gets_generic_entity(self):
        contract = json.loads(EXAMPLE.read_text())
        del contract["data_model"]
        with tempfile.TemporaryDirectory() as temp:
            order = Path(temp) / "order.json"
            order.write_text(json.dumps(contract))
            report = generator.generate(order, Path(temp) / "out")
            self.assertEqual(report["entities"], ["record"])

    def test_non_kotlin_contract_is_refused(self):
        contract = json.loads(
            (ROOT / "examples" / "inventory-catalog-flutter.project.json")
            .read_text())
        with tempfile.TemporaryDirectory() as temp:
            order = Path(temp) / "order.json"
            order.write_text(json.dumps(contract))
            with self.assertRaisesRegex(ValueError, "Kotlin generator"):
                generator.generate(order, Path(temp) / "out")

    def test_planned_kotlin_compose_semantics_unchanged(self):
        contract = copy.deepcopy(json.loads(EXAMPLE.read_text()))
        contract["target"]["stack"] = "kotlin-compose"
        plan = validate_project.build_plan(contract)
        self.assertEqual(plan["resolved_adapter"], "kotlin-compose")
        self.assertEqual(plan["adapter_status"], "planned")
        self.assertFalse(plan["source_generation_ready"])

    def test_workflow_fifo_lane_and_arm64_release(self):
        workflow = (ROOT.parent / ".github" / "workflows"
                    / "lab-kotlin.yml").read_text()
        self.assertIn("group: lumos-queue-kotlin", workflow)
        self.assertIn("queue: max", workflow)
        self.assertNotIn("cancel-in-progress", workflow)
        self.assertIn("-PlumosAbis=arm64-v8a", workflow)
        self.assertIn(":app:assembleRelease", workflow)
        self.assertIn("check-apk-icon", workflow)


if __name__ == "__main__":
    unittest.main()
