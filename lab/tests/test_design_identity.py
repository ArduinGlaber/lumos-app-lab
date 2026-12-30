from __future__ import annotations

import copy
import importlib.util
import json
import struct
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


design = _load("design")
validate_project = _load("validate_project")
flutter = _load("generate_flutter")
android_domain = _load("generate_android_domain")
starter = _load("generate_webview_starter")
SCHEMA = ROOT / "PROJECT_SPEC.schema.json"
FLUTTER_EXAMPLE = ROOT / "examples" / "inventory-catalog-flutter.project.json"
ANDROID_EXAMPLE = ROOT / "examples" / "inventory-catalog-android.project.json"


def png_size(path: Path) -> tuple[int, int]:
    data = path.read_bytes()
    assert data[:8] == b"\x89PNG\r\n\x1a\n", path
    assert data[12:16] == b"IHDR"
    return struct.unpack(">II", data[16:24])


class DesignContractTests(unittest.TestCase):
    def test_schema_accepts_design_and_rejects_invalid(self):
        project = json.loads(FLUTTER_EXAMPLE.read_text())
        project["design"] = {
            "display_name": "Stock Claro",
            "tagline": "Inventario sin fricción",
            "style": "material",
            "palette": {"seed": "#0f766e", "primary": "#0f766e", "background": "#f6fbf9"},
            "color_mode": "light",
            "density": "comfortable",
            "navigation": "chips",
            "icon": {"motif": "initials", "initials": "SC",
                     "foreground": "#ffffff", "background": "#0f766e"},
        }
        validate_project.validate_data(project, SCHEMA)
        bad = copy.deepcopy(project)
        bad["design"]["palette"]["seed"] = "teal-ish"
        with self.assertRaises(ValueError):
            validate_project.validate_data(bad, SCHEMA)
        bad2 = copy.deepcopy(project)
        bad2["design"]["icon"]["motif"] = "photo"
        with self.assertRaises(ValueError):
            validate_project.validate_data(bad2, SCHEMA)

    def test_defaults_deterministic_without_design(self):
        project = json.loads(ANDROID_EXAMPLE.read_text())
        project.pop("design", None)
        validate_project.validate_data(project, SCHEMA)
        first = design.resolve_design(project)
        second = design.resolve_design(copy.deepcopy(project))
        self.assertEqual(first, second)
        self.assertEqual(first["display_name"], project["project"]["name"])
        self.assertRegex(first["palette"]["seed"], r"^#[0-9a-f]{6}$")
        self.assertGreaterEqual(
            design.contrast_ratio(first["palette"]["on_background"],
                                  first["palette"]["background"]), 4.5)
        self.assertTrue(first["icon"]["initials"])

    def test_icon_assets_png_svg_adaptive(self):
        project = json.loads(ANDROID_EXAMPLE.read_text())
        tokens = design.resolve_design(project)
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp)
            written = design.write_icon_assets(tokens, out)
            self.assertIn("icon.svg", written)
            self.assertEqual(png_size(out / "icon-512.png"), (512, 512))
            self.assertEqual(png_size(out / "icon-192.png"), (192, 192))
            self.assertEqual(png_size(out / "favicon.png"), (64, 64))
            self.assertIn("<svg", (out / "icon.svg").read_text())
            res = out / "android" / "res"
            design.write_android_icon_resources(tokens, res)
            adaptive = (res / "mipmap-anydpi-v26" / "ic_launcher.xml").read_text()
            self.assertIn("@mipmap/ic_launcher_foreground", adaptive)
            self.assertIn("@color/ic_launcher_background", adaptive)
            self.assertEqual(
                png_size(res / "mipmap-xxxhdpi" / "ic_launcher.png"), (192, 192))
            self.assertEqual(
                png_size(res / "mipmap-xxxhdpi" / "ic_launcher_foreground.png"),
                (432, 432))

    def test_css_tokens_from_contract(self):
        project = json.loads(ANDROID_EXAMPLE.read_text())
        project["design"] = {"palette": {"seed": "#b91c1c"},
                             "color_mode": "dark", "density": "compact"}
        css = design.css_tokens(design.resolve_design(project))
        self.assertIn("--lumos-primary:#b91c1c", css)
        self.assertIn("--lumos-touch:48px", css)


class GeneratorIdentityTests(unittest.TestCase):
    def test_android_domain_has_icon_manifest_and_tokens(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "app"
            android_domain.generate(ANDROID_EXAMPLE, out)
            self.assertEqual(png_size(out / "web" / "icons" / "icon-512.png"),
                             (512, 512))
            self.assertTrue((out / "web" / "favicon.png").exists())
            css = (out / "web" / "style.css").read_text()
            self.assertIn("--lumos-primary:", css)
            self.assertIn("min-height:var(--lumos-touch)", css)
            res = out / "android" / "res"
            self.assertTrue((res / "mipmap-anydpi-v26" / "ic_launcher.xml").exists())
            identity = json.loads((out / "identity.json").read_text())
            self.assertTrue(identity["display_name"])
        manifest = (ROOT / "adapters" / "android-webview" / "template" / "app"
                    / "src" / "main" / "AndroidManifest.xml").read_text()
        self.assertIn('android:icon="@mipmap/ic_launcher"', manifest)
        self.assertIn('android:roundIcon="@mipmap/ic_launcher_round"', manifest)

    def test_flutter_overlay_identity_and_workflow(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "app"
            flutter.generate(FLUTTER_EXAMPLE, out)
            self.assertEqual(png_size(out / "assets" / "icon" / "icon-512.png"),
                             (512, 512))
            pubspec = (out / "pubspec.yaml").read_text()
            self.assertIn("assets/icon/", pubspec)
            main = (out / "lib" / "main.dart").read_text()
            self.assertNotIn("Colors.indigo", main)
            self.assertIn("colorSchemeSeed", main)
            self.assertTrue(
                (out / "android" / "res" / "mipmap-anydpi-v26"
                 / "ic_launcher.xml").exists())
            self.assertTrue((out / "web" / "favicon.png").exists())
        workflow = (ROOT.parent / ".github" / "workflows"
                    / "lab-flutter.yml").read_text()
        self.assertIn("apply-flutter", workflow)
        self.assertIn("check-apk-icon", workflow)

    def test_starter_identity(self):
        example = ROOT / "examples" / "hello-lumos.project.json"
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "app"
            starter.generate(example, out)
            self.assertTrue((out / "web" / "favicon.png").exists())
            self.assertIn("--lumos-primary:",
                          (out / "web" / "style.css").read_text())
            self.assertTrue((out / "android" / "res").exists())


if __name__ == "__main__":
    unittest.main()
