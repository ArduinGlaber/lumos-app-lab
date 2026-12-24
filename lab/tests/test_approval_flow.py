from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))

from approval_flow import (
    ApprovalFlowError,
    ApprovalRequiredError,
    request_checkpoint,
    require_checkpoint_approval,
    resolve_checkpoint,
)
from project_store import ProjectStore


class ApprovalFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "projects.sqlite3"
        self.store = ProjectStore(self.database)
        self.store.create_project({
            "project_id": "sample-project",
            "name": "Sample Project",
            "status": "planning",
        })

    def tearDown(self):
        self.temp.cleanup()

    def test_checkpoints_must_be_requested_and_approved_in_order(self):
        with self.assertRaisesRegex(ApprovalFlowError, "expected 'implementation_plan'"):
            request_checkpoint(self.store, "sample-project", "implementation_plan", "Plan")

        request_checkpoint(self.store, "sample-project", "implementation_plan", "Review the brief")
        with self.assertRaisesRegex(ApprovalFlowError, "already awaiting"):
            request_checkpoint(self.store, "sample-project", "implementation_plan", "Duplicate request")
        with self.assertRaises(ApprovalRequiredError):
            require_checkpoint_approval(self.store, "sample-project", "implementation_plan")

        resolve_checkpoint(self.store, "sample-project", "implementation_plan", "approved")
        require_checkpoint_approval(self.store, "sample-project", "implementation_plan")
        request_checkpoint(self.store, "sample-project", "implementation_plan", "Review implementation plan")

    def test_rejection_or_requested_changes_do_not_unlock_next_checkpoint(self):
        request_checkpoint(self.store, "sample-project", "implementation_plan", "Review the brief")
        resolve_checkpoint(self.store, "sample-project", "implementation_plan", "changes_requested", "Clarify scope")
        with self.assertRaises(ApprovalRequiredError):
            require_checkpoint_approval(self.store, "sample-project", "implementation_plan")
        with self.assertRaisesRegex(ApprovalFlowError, "expected 'implementation_plan'"):
            request_checkpoint(self.store, "sample-project", "implementation_plan", "Plan")

        request_checkpoint(self.store, "sample-project", "implementation_plan", "Review revised brief")
        resolve_checkpoint(self.store, "sample-project", "implementation_plan", "rejected", "Not approved")
        with self.assertRaises(ApprovalRequiredError):
            require_checkpoint_approval(self.store, "sample-project", "implementation_plan")

    def test_decision_must_match_the_pending_checkpoint_and_valid_vocabulary(self):
        request_checkpoint(self.store, "sample-project", "implementation_plan", "Review the brief")
        with self.assertRaisesRegex(ApprovalFlowError, "not the pending"):
            resolve_checkpoint(self.store, "sample-project", "implementation_plan", "approved")
        with self.assertRaisesRegex(ApprovalFlowError, "decision must be"):
            resolve_checkpoint(self.store, "sample-project", "implementation_plan", "maybe")

    def test_checkpoint_history_survives_store_reopening(self):
        request_checkpoint(self.store, "sample-project", "implementation_plan", "Review the brief")
        resolve_checkpoint(self.store, "sample-project", "implementation_plan", "approved")
        reopened = ProjectStore(self.database)
        require_checkpoint_approval(reopened, "sample-project", "implementation_plan")
        events = reopened.events_for("sample-project")
        self.assertEqual(
            [event["event_type"] for event in events],
            ["project_created", "approval_checkpoint_requested", "approval_checkpoint_resolved"],
        )

    def test_unknown_checkpoint_is_rejected(self):
        with self.assertRaisesRegex(ApprovalFlowError, "Unknown checkpoint"):
            request_checkpoint(self.store, "sample-project", "unlisted", "Review")


if __name__ == "__main__":
    unittest.main()
