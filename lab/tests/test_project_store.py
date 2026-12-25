from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "engine" / "project_store.py"
SPEC = importlib.util.spec_from_file_location("project_store", MODULE_PATH)
project_store = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(project_store)


class ProjectStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "projects.sqlite3"
        self.store = project_store.ProjectStore(self.database)

    def tearDown(self):
        self.temp.cleanup()

    def sample_project(self):
        return {
            "project_id": "whatsapp-bulk",
            "name": "WhatsApp Bulk",
            "repository": "ArduinGlaber/WhatsApp-bulk-imagen-",
            "branch": "main",
            "commit_sha": "c2ac66d",
            "contract_version": 1,
            "adapter_id": "kotlin-compose",
            "status": "active",
            "current_task": "Inspect campaign architecture",
            "next_action": "Define persistent campaign model",
            "approvals": [{"decision": "independent-repository", "approved": True}],
            "known_failures": [{"summary": "Room persistence is not implemented"}],
        }

    def test_project_state_events_and_evidence_survive_reopening_database(self):
        created = self.store.create_project(self.sample_project())
        self.assertEqual(created["revision"], 1)
        self.assertEqual(created["adapter_id"], "kotlin-compose")

        self.store.record_event("whatsapp-bulk", "root_cause", {"layer": "persistence", "finding": "Room is planned only"})
        evidence_id = self.store.record_evidence(
            "whatsapp-bulk",
            {
                "kind": "build",
                "status": "success",
                "source_commit": "c2ac66d",
                "environment": "GitHub Actions / Ubuntu",
                "toolchain": {"java": "17", "gradle": "8.11.1"},
                "report_uri": "https://example.invalid/build/123",
                "artifact_sha256": "a" * 64,
                "details": {"task": "assembleDebug"},
            },
        )

        reopened = project_store.ProjectStore(self.database)
        state = reopened.resume_project("whatsapp-bulk")
        self.assertEqual(state["project"]["name"], "WhatsApp Bulk")
        self.assertEqual(state["project"]["next_action"], "Define persistent campaign model")
        self.assertEqual([event["event_type"] for event in state["events"]], [
            "project_created", "root_cause", "build_evidence_recorded"
        ])
        self.assertEqual(state["evidence"][0]["evidence_id"], evidence_id)
        self.assertEqual(state["evidence"][0]["artifact_sha256"], "a" * 64)
        self.assertEqual(state["evidence"][0]["toolchain"]["java"], "17")

    def test_updates_use_optimistic_revision_and_append_event(self):
        self.store.create_project(self.sample_project())
        updated = self.store.update_project(
            "whatsapp-bulk",
            {"status": "blocked", "next_action": "Implement Room adapter"},
            expected_revision=1,
        )
        self.assertEqual(updated["revision"], 2)
        self.assertEqual(updated["status"], "blocked")
        with self.assertRaisesRegex(project_store.ProjectConflictError, "revision conflict"):
            self.store.update_project(
                "whatsapp-bulk", {"status": "active"}, expected_revision=1
            )
        self.assertEqual(self.store.events_for("whatsapp-bulk")[-1]["event_type"], "project_updated")

    def test_credentials_are_rejected_from_project_event_and_evidence_payloads(self):
        with self.assertRaisesRegex(project_store.ProjectStoreError, "Credential-like field"):
            self.store.create_project({**self.sample_project(), "api_key": "do-not-store"})
        self.store.create_project(self.sample_project())
        with self.assertRaisesRegex(project_store.ProjectStoreError, "Credential-like field"):
            self.store.record_event("whatsapp-bulk", "debug", {"nested": {"access_token": "do-not-store"}})
        with self.assertRaisesRegex(project_store.ProjectStoreError, "Credential-like field"):
            self.store.record_evidence(
                "whatsapp-bulk",
                {"kind": "build", "status": "success", "details": {"private_key": "do-not-store"}},
            )

    def test_invalid_evidence_hash_and_unknown_project_are_rejected(self):
        self.store.create_project(self.sample_project())
        with self.assertRaisesRegex(project_store.ProjectStoreError, "64 hexadecimal"):
            self.store.record_evidence(
                "whatsapp-bulk",
                {"kind": "artifact", "status": "success", "artifact_sha256": "bad"},
            )
        with self.assertRaisesRegex(project_store.ProjectStoreError, "Unknown project"):
            self.store.get_project("missing-project")

    def test_unknown_project_fields_are_not_silently_persisted(self):
        with self.assertRaisesRegex(project_store.ProjectStoreError, "Unsupported project fields"):
            self.store.create_project({**self.sample_project(), "unreviewed_data": "value"})


if __name__ == "__main__":
    unittest.main()
