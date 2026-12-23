from __future__ import annotations

import importlib.util
import io
import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "engine" / "inspect_apk.py"
SPEC = importlib.util.spec_from_file_location("inspect_apk", MODULE_PATH)
inspect_module = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(inspect_module)


class ApkInspectorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.apk = Path(self.temp.name) / "sample.apk"
        nested = io.BytesIO()
        with zipfile.ZipFile(nested, "w", compression=zipfile.ZIP_DEFLATED) as app:
            app.writestr("server.pyc", b"python-bytecode")
            app.writestr("web/app.js", b"console.log('sample')")
            app.writestr("web/index.html", b"<main>sample</main>")
            app.writestr("web/style.css", b"body{}")
        with zipfile.ZipFile(self.apk, "w", compression=zipfile.ZIP_DEFLATED) as apk:
            apk.writestr("AndroidManifest.xml", b"binary-manifest")
            apk.writestr("resources.arsc", b"resource-table")
            apk.writestr("classes.dex", b"dex-data")
            apk.writestr("lib/arm64-v8a/libpython3.12.so", b"python")
            apk.writestr("lib/arm64-v8a/libsqlite3_python.so", b"sqlite")
            apk.writestr("assets/chaquopy/app.imy", nested.getvalue())

    def tearDown(self):
        self.temp.cleanup()

    def test_inspects_apk_structure_runtime_and_recovery_limits(self):
        report = inspect_module.inspect_apk(self.apk)
        self.assertEqual(report["report_version"], 1)
        self.assertEqual(report["apk"]["size_bytes"], self.apk.stat().st_size)
        self.assertEqual(len(report["apk"]["sha256"]), 64)
        self.assertEqual(report["apk"]["zip_integrity"], "ok")
        self.assertTrue(report["structure"]["manifest_present"])
        self.assertTrue(report["structure"]["resource_table_present"])
        self.assertEqual(report["structure"]["abis"], ["arm64-v8a"])
        self.assertEqual([item["path"] for item in report["structure"]["dex_files"]], ["classes.dex"])
        self.assertTrue(report["runtime_indicators"]["python_native_runtime_present"])
        self.assertTrue(report["runtime_indicators"]["sqlite_native_runtime_present"])
        payload = report["nested_application_payload"]
        self.assertEqual(payload["python_source_files"], [])
        self.assertEqual(payload["python_bytecode_files"], ["server.pyc"])
        self.assertIn("web/app.js", payload["web_assets"])
        self.assertTrue(report["recovery_assessment"]["web_assets_recoverable"])
        self.assertFalse(report["recovery_assessment"]["python_source_recoverable"])
        self.assertFalse(report["recovery_assessment"]["original_source_recovery_guaranteed"])

    def test_rejects_non_zip_input(self):
        invalid = Path(self.temp.name) / "not-an-apk.apk"
        invalid.write_bytes(b"not a zip")
        with self.assertRaisesRegex(ValueError, "not a readable APK"):
            inspect_module.inspect_apk(invalid)

    def test_rejects_missing_file(self):
        with self.assertRaisesRegex(ValueError, "does not exist"):
            inspect_module.inspect_apk(Path(self.temp.name) / "missing.apk")


if __name__ == "__main__":
    unittest.main()
