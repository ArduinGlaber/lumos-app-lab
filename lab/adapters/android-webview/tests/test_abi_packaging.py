from pathlib import Path
import re
import unittest


ROOT = Path(__file__).resolve().parents[4]
GRADLE_FILE = ROOT / "lab/adapters/android-webview/template/app/build.gradle"
WORKFLOW_FILE = ROOT / ".github/workflows/lab-android-webview.yml"


class AbiPackagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gradle = GRADLE_FILE.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW_FILE.read_text(encoding="utf-8")

    def test_template_uses_one_abi_selection_mechanism(self):
        self.assertIn("splits {", self.gradle)
        self.assertIn("include 'arm64-v8a', 'x86_64'", self.gradle)
        self.assertIn("universalApk false", self.gradle)
        self.assertNotRegex(self.gradle, r"\\babiFilters\\b")

    def test_workflow_publishes_arm64_only_and_tests_x86_64(self):
        self.assertIn("app-arm64-v8a-debug.apk", self.workflow)
        self.assertIn("app-x86_64-debug.apk", self.workflow)
        self.assertIn("lumos-android-arm64-light", self.workflow)
        self.assertIn('adb install "$RUNNER_TEMP/emulator-apk/lumos-field-notes-x86_64-debug.apk"', self.workflow)
        self.assertIn('sha256sum "$RUNNER_TEMP/apk/lumos-field-notes-arm64-v8a-debug.apk"', self.workflow)
        self.assertNotIn("$RUNNER_TEMP/emulator-apk/", self.workflow.split("- name: Upload lightweight ARM64 APK and checksum", 1)[1].split("- name:", 1)[0])


if __name__ == "__main__":
    unittest.main()
