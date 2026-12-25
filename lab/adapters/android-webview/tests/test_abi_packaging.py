from pathlib import Path
import unittest


ROOT = Path(__file__).resolve().parents[4]
GRADLE_FILE = ROOT / "lab/adapters/android-webview/template/app/build.gradle"
WORKFLOW_FILE = ROOT / ".github/workflows/lab-android-webview.yml"
PERSISTENCE_SCRIPT = ROOT / "lab/adapters/android-webview/e2e/run_force_stop_persistence.sh"


class AbiPackagingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.gradle = GRADLE_FILE.read_text(encoding="utf-8")
        cls.workflow = WORKFLOW_FILE.read_text(encoding="utf-8")
        cls.persistence_script = PERSISTENCE_SCRIPT.read_text(encoding="utf-8")

    def test_chaquopy_uses_one_parameterized_abi_selector(self):
        self.assertIn("providers.gradleProperty('lumosAbis')", self.gradle)
        self.assertIn("getOrElse('arm64-v8a,x86_64')", self.gradle)
        self.assertIn("ndk { abiFilters(*lumosAbis) }", self.gradle)
        self.assertNotIn("splits {", self.gradle)
        self.assertIn("Unsupported lumosAbis", self.gradle)

    def test_force_stop_harness_reinstalls_from_emulator_abi_artifact(self):
        self.assertIn(
            '${RUNNER_TEMP}/emulator-apk/lumos-field-notes-x86_64-debug.apk',
            self.persistence_script,
        )
        self.assertNotIn(
            '${RUNNER_TEMP}/apk/lumos-field-notes-reference-debug.apk',
            self.persistence_script,
        )

    def test_workflow_builds_each_abi_and_publishes_arm64_only(self):
        self.assertIn("-PlumosAbis=x86_64 :app:assembleDebug :app:assembleDebugAndroidTest", self.workflow)
        self.assertIn("-PlumosAbis=arm64-v8a :app:assembleDebug", self.workflow)
        self.assertIn("-PlumosAbis=x86_64 :app:connectedDebugAndroidTest", self.workflow)
        self.assertIn("lumos-android-arm64-light", self.workflow)
        self.assertIn('adb install "$RUNNER_TEMP/emulator-apk/lumos-field-notes-x86_64-debug.apk"', self.workflow)
        self.assertIn('sha256sum "$RUNNER_TEMP/apk/lumos-field-notes-arm64-v8a-debug.apk"', self.workflow)
        upload = self.workflow.split("- name: Upload lightweight ARM64 APK and checksum", 1)[1].split("- name:", 1)[0]
        self.assertIn("${{ runner.temp }}/apk/", upload)
        self.assertNotIn("emulator-apk", upload)


if __name__ == "__main__":
    unittest.main()
