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
SPEC = importlib.util.spec_from_file_location("register_project", ENGINE / "register_project.py")
register_module = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(register_module)
PROJECT_SPEC = ROOT / "examples" / "simple-field-notes.project.json"


class RegisterProjectTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.database = Path(self.temp.name) / "projects.sqlite3"

    def tearDown(self):
        self.temp.cleanup()

    def write_contract(self, project, filename):
        path = Path(self.temp.name) / filename
        path.write_text(json.dumps(project), encoding="utf-8")
        return path

    def test_registers_supported_create_contract_and_initial_activity(self):
        state = register_module.register_project(PROJECT_SPEC, self.database)
        project = state["project"]
        self.assertEqual(project["project_id"], "field-notes")
        self.assertEqual(project["adapter_id"], "python-webview")
        self.assertEqual(project["status"], "planning")
        self.assertEqual(project["next_action"], "generate_python_web_source")
        self.assertEqual([event["event_type"] for event in state["events"]], [
            "project_created", "contract_registered"
        ])

    def test_registers_hello_lumos_with_generic_python_webview_starter(self):
        hello_spec = ROOT / "examples" / "hello-lumos.project.json"
        state = register_module.register_project(hello_spec, self.database)
        self.assertEqual(state["project"]["project_id"], "hello-lumos")
        self.assertEqual(state["project"]["adapter_id"], "python-webview-starter")
        self.assertEqual(state["project"]["status"], "planning")
        self.assertEqual(state["project"]["next_action"], "generate_domain_neutral_webview_scaffold")
        self.assertEqual(
            [event["event_type"] for event in state["events"]],
            ["project_created", "contract_registered"],
        )

    def test_registers_whatsapp_bulk_kotlin_compose_contract_as_blocked_without_python_fallback(self):
        wbs_spec = ROOT / "examples" / "whatsapp-bulk.project.json"
        state = register_module.register_project(wbs_spec, self.database)
        self.assertEqual(state["project"]["project_id"], "whatsapp-bulk")
        self.assertEqual(state["project"]["status"], "blocked")
        self.assertEqual(state["project"]["adapter_id"], "kotlin-compose")
        self.assertNotIn("generate_python_web_source", str(state["events"]))
        self.assertTrue(state["project"]["known_failures"])
        self.assertTrue(any(
            "has no executable generator/build pipeline" in item["message"]
            for item in state["project"]["known_failures"]
        ))

    def test_kotlin_modify_contract_remains_blocked_without_native_patch_adapter(self):
        project = json.loads(
            (ROOT / "examples" / "whatsapp-bulk.project.json").read_text(encoding="utf-8")
        )
        project["brief"]["mode"] = "modify"
        project["source"] = {
            "repository": "owner/whatsapp-bulk",
            "base_ref": "main",
            "working_branch": "lumos/whatsapp-change",
        }
        path = self.write_contract(project, "whatsapp-modify.json")
        state = register_module.register_project(path, self.database)
        self.assertEqual(state["project"]["adapter_id"], "kotlin-compose")
        self.assertEqual(state["project"]["status"], "blocked")
        self.assertTrue(any("No executable modification adapter" in item["message"]
                            for item in state["project"]["known_failures"]))

    def test_registers_modify_contract_with_repository_and_executor_blocker(self):
        project = json.loads(PROJECT_SPEC.read_text(encoding="utf-8"))
        project["brief"]["mode"] = "modify"
        project["source"] = {
            "repository": "owner/field-notes",
            "base_ref": "main",
            "working_branch": "lumos/modify-field-notes",
        }
        path = self.write_contract(project, "modify.json")
        state = register_module.register_project(path, self.database)
        self.assertEqual(state["project"]["repository"], "owner/field-notes")
        self.assertEqual(state["project"]["branch"], "lumos/modify-field-notes")
        self.assertEqual(state["project"]["status"], "planning")
        self.assertEqual(state["project"]["next_action"], "inspect_existing_repository")
        self.assertTrue(any("existing local clone and a reviewed unified diff" in item["message"]
                            for item in state["project"]["known_failures"]))


if __name__ == "__main__":
    unittest.main()
