from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))

from project_change_flow import (
    ProjectChangeError,
    StaleWorkContextError,
    begin_project_task,
    complete_project_task,
    initialize_project_revisions,
    request_project_change,
    require_current_task_context,
    resolve_project_change,
    resume_project_work,
    revise_project_change,
)
from project_store import ProjectStore


class ProjectChangeFlowTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "projects.sqlite3"
        self.store = ProjectStore(self.database)
        self.store.create_project({
            "project_id": "sample-project",
            "name": "Sample Project",
            "status": "planning",
        })
        self.spec_v1 = {"name": "Catalog", "requirements": ["list items"]}
        self.plan_v1 = {"tasks": ["catalog-list", "catalog-search"]}
        initialize_project_revisions(
            self.store, "sample-project", self.spec_v1, self.plan_v1
        )

    def tearDown(self):
        self.temp.cleanup()

    def _request(self, change_id="add-search"):
        return request_project_change(
            self.store,
            "sample-project",
            change_id,
            "Add searchable catalog items",
            {"name": "Catalog", "requirements": ["list items", "search items"]},
            {"tasks": ["catalog-list", "catalog-search"]},
            {
                "summary": "Search behavior and its acceptance test are affected.",
                "affected_requirements": ["search items"],
                "affected_acceptance_criteria": ["catalog results can be searched"],
                "affected_tasks": ["catalog-search"],
            },
        )

    def test_change_is_proposed_without_replacing_active_revision(self):
        self._request()
        state = resume_project_work(self.store, "sample-project")
        self.assertEqual(state["active_revisions"]["specification_revision"], 1)
        self.assertEqual(state["active_revisions"]["specification"], self.spec_v1)
        self.assertEqual(len(state["pending_changes"]), 1)
        with self.assertRaisesRegex(ProjectChangeError, "awaits a decision"):
            begin_project_task(self.store, "sample-project", "catalog-search")

    def test_approved_change_activates_revisions_and_invalidates_only_affected_tasks(self):
        affected_context = begin_project_task(self.store, "sample-project", "catalog-search")
        unrelated_context = begin_project_task(self.store, "sample-project", "catalog-list")
        self._request()
        resolve_project_change(self.store, "sample-project", "add-search", "approved")

        with self.assertRaises(StaleWorkContextError):
            require_current_task_context(self.store, "sample-project", affected_context)
        require_current_task_context(self.store, "sample-project", unrelated_context)

        state = resume_project_work(self.store, "sample-project")
        self.assertEqual(state["active_revisions"]["specification_revision"], 2)
        self.assertEqual(state["active_revisions"]["plan_revision"], 2)
        self.assertEqual(state["active_revisions"]["specification"]["requirements"],
                         ["list items", "search items"])
        self.assertEqual(state["pending_changes"], [])
        self.assertEqual(state["tasks"]["catalog-search"]["status"], "stale")
        self.assertEqual(state["tasks"]["catalog-list"]["status"], "in_progress")

        fresh_context = begin_project_task(self.store, "sample-project", "catalog-search")
        self.assertEqual(fresh_context["specification_revision"], 2)
        complete_project_task(self.store, "sample-project", fresh_context, {"tests": "passed"})

    def test_changes_requested_can_be_revised_and_then_approved(self):
        self._request()
        resolve_project_change(
            self.store, "sample-project", "add-search", "changes_requested",
            "Clarify search matching behavior.",
        )
        revised_spec = {
            "name": "Catalog",
            "requirements": ["list items", "search items by name"],
        }
        revised_plan = {"tasks": ["catalog-list", "catalog-search-by-name"]}
        revise_project_change(
            self.store,
            "sample-project",
            "add-search",
            "Clarify name matching",
            revised_spec,
            revised_plan,
            {
                "summary": "Search is limited to item names.",
                "affected_requirements": ["search items by name"],
                "affected_acceptance_criteria": ["matching item names are returned"],
                "affected_tasks": ["catalog-search"],
            },
        )
        state = resume_project_work(self.store, "sample-project")
        self.assertEqual(len(state["pending_changes"]), 1)
        self.assertEqual(state["active_revisions"]["specification_revision"], 1)
        resolve_project_change(self.store, "sample-project", "add-search", "approved")
        state = resume_project_work(self.store, "sample-project")
        self.assertEqual(state["active_revisions"]["specification"], revised_spec)
        self.assertEqual(state["active_revisions"]["implementation_plan"], revised_plan)

    def test_rejected_change_does_not_activate_or_block_future_work(self):
        self._request()
        resolve_project_change(self.store, "sample-project", "add-search", "rejected", "Out of scope.")
        state = resume_project_work(self.store, "sample-project")
        self.assertEqual(state["active_revisions"]["specification_revision"], 1)
        self.assertEqual(state["pending_changes"], [])
        context = begin_project_task(self.store, "sample-project", "catalog-search")
        require_current_task_context(self.store, "sample-project", context)

    def test_resume_restores_revisions_change_history_and_task_state(self):
        context = begin_project_task(self.store, "sample-project", "catalog-list")
        complete_project_task(self.store, "sample-project", context, {"output": "list endpoint"})
        self._request()
        reopened = ProjectStore(self.database)
        state = resume_project_work(reopened, "sample-project")
        self.assertEqual(state["tasks"]["catalog-list"]["status"], "completed")
        self.assertEqual(state["active_revisions"]["specification_revision"], 1)
        self.assertEqual(state["pending_changes"][0]["change_id"], "add-search")
        self.assertTrue(state["events"])
        self.assertEqual(state["evidence"], [])

    def test_only_one_change_can_be_pending_and_change_ids_are_not_reused(self):
        self._request()
        with self.assertRaisesRegex(ProjectChangeError, "already awaiting"):
            self._request("second-change")
        resolve_project_change(self.store, "sample-project", "add-search", "rejected")
        with self.assertRaisesRegex(ProjectChangeError, "already exists"):
            self._request()

    def test_affected_task_list_is_required_and_wildcard_is_exclusive(self):
        with self.assertRaisesRegex(ProjectChangeError, "affected_tasks"):
            request_project_change(
                self.store, "sample-project", "bad-change", "Missing impact",
                self.spec_v1, self.plan_v1, {"affected_tasks": []},
            )
        with self.assertRaisesRegex(ProjectChangeError, r"Use '\*' alone"):
            request_project_change(
                self.store, "sample-project", "bad-change", "Invalid wildcard",
                self.spec_v1, self.plan_v1, {"affected_tasks": ["*", "catalog-list"]},
            )

    def test_project_store_secret_field_policy_is_preserved(self):
        self.store.create_project({
            "project_id": "secret-project",
            "name": "Secret Project",
            "status": "planning",
        })
        with self.assertRaisesRegex(ValueError, "Credential-like field"):
            initialize_project_revisions(
                self.store, "secret-project",
                {"name": "Catalog", "api_key": "must-not-be-stored"},
                self.plan_v1,
            )

    def test_duplicate_baseline_and_unknown_change_decision_are_rejected(self):
        with self.assertRaisesRegex(ProjectChangeError, "already been initialized"):
            initialize_project_revisions(
                self.store, "sample-project", self.spec_v1, self.plan_v1
            )
        self._request()
        with self.assertRaisesRegex(ProjectChangeError, "decision must be"):
            resolve_project_change(self.store, "sample-project", "add-search", "maybe")
        with self.assertRaisesRegex(ProjectChangeError, "not awaiting"):
            resolve_project_change(self.store, "sample-project", "unknown-change", "approved")


if __name__ == "__main__":
    unittest.main()
