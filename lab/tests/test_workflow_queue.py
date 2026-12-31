import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
QUEUED = [
    "lab-android-webview.yml",
    "lab-project-contract.yml",
    "lab-flutter.yml",
    "lab-kotlin.yml",
    "factory-work-order.yml",
    "panel-pages.yml",
]

class WorkflowQueueTests(unittest.TestCase):
    def test_heavy_workflows_have_fifo_lanes_without_cancellation(self):
        for name in QUEUED:
            text = (ROOT / ".github" / "workflows" / name).read_text()
            self.assertIn("group: lumos-queue-", text, name)
            self.assertIn("queue: max", text, name)
            self.assertNotIn("cancel-in-progress", text, name)

if __name__ == "__main__":
    unittest.main()
