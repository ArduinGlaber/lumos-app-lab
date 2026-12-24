from __future__ import annotations

import tempfile
import unittest
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
import sys
sys.path.insert(0, str(ROOT / "engine"))
from apk_recovery import ApkInspectionError, inspect_apk, recover_apk
from project_inspection import inspect_project


class ApkRecoveryTests(unittest.TestCase):
    def test_inspects_apk_structure_and_does_not_claim_original_source(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "sample.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", "<manifest package='org.example.demo'/>")
                archive.writestr("classes.dex", b"dex\\n035\\x00" + b"hello-visible-string")
                archive.writestr("assets/index.html", "<h1>Bundled UI</h1>")
                archive.writestr("resources.arsc", b"compiled")
            report = inspect_apk(str(apk))
            self.assertEqual(report["format"], "android-apk")
            self.assertEqual(report["manifest"]["package"], "org.example.demo")
            self.assertIn("assets/index.html", report["recoverable_source_candidates"])
            self.assertFalse(report["recovery_assessment"]["original_source_recovered"])
            self.assertTrue(report["summary"]["has_dex_bytecode"])

    def test_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "bad.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("../escape.txt", "no")
            with self.assertRaisesRegex(ApkInspectionError, "Unsafe archive path"):
                inspect_apk(str(apk))

    def test_rejects_expansion_limit(self):
        with tempfile.TemporaryDirectory() as tmp:
            apk = Path(tmp) / "large.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", "x" * (65 * 1024 * 1024))
            with self.assertRaisesRegex(ApkInspectionError, "size limit"):
                inspect_apk(str(apk))


    def test_extracts_packaged_assets_and_compiled_components_without_claiming_reconstruction(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            apk = root / "bundle.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", "<manifest package='org.example.demo'/>")
                archive.writestr("classes.dex", b"dex\\n035\\x00" + b"compiled-bytecode")
                archive.writestr("assets/index.html", "<h1>Packaged UI</h1>")
                archive.writestr("assets/app.js", "console.log('bundled');")
                archive.writestr("res/drawable/icon.xml", "<vector/>")
            output = root / "recovery"
            report = recover_apk(str(apk), str(output))
            self.assertEqual(report["extraction"]["files_extracted"], 5)
            self.assertTrue((output / "recovered/source_candidates/assets/index.html").is_file())
            self.assertTrue((output / "recovered/compiled_components/classes.dex").is_file())
            self.assertTrue((output / "recovery-report.json").is_file())
            self.assertFalse(report["extraction"]["buildable_project_reconstructed"])
            self.assertFalse(report["recovery_assessment"]["original_source_recovered"])

    def test_recovery_rejects_nonempty_destination(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            apk = root / "sample.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", "<manifest/>")
            output = root / "existing"
            output.mkdir()
            (output / "keep.txt").write_text("preserve", encoding="utf-8")
            with self.assertRaisesRegex(ApkInspectionError, "not empty"):
                recover_apk(str(apk), str(output))
            self.assertEqual((output / "keep.txt").read_text(encoding="utf-8"), "preserve")


    def test_optional_decompiler_reports_missing_tool_without_failing_asset_extraction(self):
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            apk = root / "sample.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", "<manifest/>")
                archive.writestr("assets/index.html", "<h1>UI</h1>")
            with patch("shutil.which", return_value=None):
                report = recover_apk(str(apk), str(root / "out"), use_jadx=True)
            self.assertEqual(report["recovery_tools"]["jadx"]["status"], "unavailable")
            self.assertTrue((root / "out/recovered/source_candidates/assets/index.html").is_file())


    def test_rejects_windows_path_separators_and_zip_symlinks(self):
        import stat
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            bad_path = root / "backslash.apk"
            with zipfile.ZipFile(bad_path, "w") as archive:
                archive.writestr("assets\\..\\escape.txt", "unsafe")
            with self.assertRaisesRegex(ApkInspectionError, "Unsafe archive path"):
                inspect_apk(str(bad_path))

            symlink_apk = root / "symlink.apk"
            info = zipfile.ZipInfo("assets/link")
            info.create_system = 3
            info.external_attr = (stat.S_IFLNK | 0o777) << 16
            with zipfile.ZipFile(symlink_apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", "<manifest/>")
                archive.writestr(info, "outside-target")
            with self.assertRaisesRegex(ApkInspectionError, "Symbolic link"):
                recover_apk(str(symlink_apk), str(root / "symlink-output"))


    def test_apktool_decode_and_rebuild_are_reported_separately(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            apk = root / "sample.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", "<manifest/>")
            output = root / "out"

            def fake_run(command, **_kwargs):
                if command[1] == "d":
                    (output / "apktool").mkdir(parents=True, exist_ok=True)
                elif command[1] == "b":
                    Path(command[command.index("-o") + 1]).write_bytes(b"rebuilt-apk")
                return SimpleNamespace(returncode=0)

            with patch("shutil.which", return_value="/usr/bin/apktool"), patch("subprocess.run", side_effect=fake_run):
                report = recover_apk(str(apk), str(output), use_apktool=True)
            self.assertEqual(report["recovery_tools"]["apktool"]["status"], "success")
            self.assertEqual(report["recovery_tools"]["apktool_build"]["status"], "success")
            self.assertEqual(len(report["recovery_tools"]["apktool_build"]["sha256"]), 64)
            self.assertFalse(report["recovery_assessment"]["buildable_project_reconstructed"])


class ProjectInspectionTests(unittest.TestCase):
    def test_inventory_detects_stack_and_hashes_without_running_project(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "pyproject.toml").write_text("[project]\\nname='demo'\\n", encoding="utf-8")
            (root / "main.py").write_text("print('not executed')", encoding="utf-8")
            report = inspect_project(root)
            self.assertEqual(report["detected_stacks"], ["python"])
            self.assertEqual(report["file_count"], 2)
            self.assertFalse(report["modification_readiness"]["tests_executed"])
            self.assertEqual(len(report["files"][0]["sha256"]), 64)

    def test_skips_symlinked_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            outside = root.parent / (root.name + "-outside")
            outside.write_text("private", encoding="utf-8")
            try:
                (root / "link").symlink_to(outside)
                report = inspect_project(root)
                self.assertEqual(report["skipped"]["symlinks"], 1)
                self.assertEqual(report["file_count"], 0)
            finally:
                outside.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
