from __future__ import annotations
import copy
import importlib.util
import json
import unittest
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
MODULE_PATH = ROOT / "engine" / "validate_project.py"
SPEC = importlib.util.spec_from_file_location("validate_project", MODULE_PATH)
validate_project = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
SPEC.loader.exec_module(validate_project)
EXAMPLE = ROOT / "examples" / "simple-field-notes.project.json"
SCHEMA = ROOT / "PROJECT_SPEC.schema.json"

class ProjectContractTests(unittest.TestCase):
    def setUp(self):
        self.project = validate_project.load_json(EXAMPLE)

    def test_example_contract_is_valid(self):
        result = validate_project.validate(EXAMPLE, SCHEMA)
        self.assertEqual(result["project"]["id"], "field-notes")

    def test_plan_is_explicitly_not_generation_ready(self):
        plan = validate_project.build_plan(self.project)
        self.assertEqual(plan["status"], "source_generation_available")
        self.assertTrue(plan["source_generation_ready"])
        self.assertEqual(plan["resolved_adapter"], "python-webview")
        self.assertFalse(plan["generation_ready"])
        self.assertIn("generate_python_web_source", plan["planned_stages"])

    def test_real_data_in_ci_is_rejected(self):
        project = copy.deepcopy(self.project)
        project["privacy"]["real_data_allowed_in_ci"] = True
        temp = ROOT / "examples" / "_invalid-private-data.tmp.json"
        try:
            temp.write_text(json.dumps(project), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "real_data_allowed_in_ci"):
                validate_project.validate(temp, SCHEMA)
        finally:
            temp.unlink(missing_ok=True)

    def test_duplicate_requirement_ids_are_rejected(self):
        project = copy.deepcopy(self.project)
        project["requirements"].append(copy.deepcopy(project["requirements"][0]))
        temp = ROOT / "examples" / "_invalid-duplicate.tmp.json"
        try:
            temp.write_text(json.dumps(project), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "duplicate IDs"):
                validate_project.validate(temp, SCHEMA)
        finally:
            temp.unlink(missing_ok=True)

    def test_kotlin_compose_is_not_routed_to_python_notes_generator(self):
        project = copy.deepcopy(self.project)
        project["project"]["id"] = "sample-messenger"
        project["project"]["name"] = "Sample Messenger"
        project["project"]["domain"] = "messaging"
        project["brief"]["user_goal"] = "Create an Android messaging application."
        project["target"]["stack"] = "kotlin-compose"
        project["target"]["frontend"] = "native"
        project["target"]["backend"] = "none"
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "kotlin-compose")
        self.assertEqual(plan["adapter_status"], "planned")
        self.assertFalse(plan["source_generation_ready"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])
        self.assertTrue(any("no executable generator" in item for item in plan["blocked_on"]))

    def test_unknown_domain_does_not_fall_back_to_field_notes(self):
        project = copy.deepcopy(self.project)
        project["project"]["id"] = "unknown-domain"
        project["project"]["domain"] = "inventory"
        project["brief"]["user_goal"] = "Create an inventory management application."
        plan = validate_project.build_plan(project)
        self.assertIsNone(plan["resolved_adapter"])
        self.assertEqual(plan["adapter_status"], "unsupported")
        self.assertFalse(plan["source_generation_ready"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])

    def test_adapter_registry_declares_kotlin_as_planned(self):
        registry = validate_project.load_adapter_registry()
        kotlin = next(item for item in registry["adapters"] if item["id"] == "kotlin-compose")
        self.assertEqual(kotlin["status"], "planned")
        self.assertIsNone(kotlin["generator"])

    def test_adapter_registry_rejects_implemented_entry_without_generator(self):
        registry = validate_project.load_adapter_registry()
        kotlin = next(item for item in registry["adapters"] if item["id"] == "kotlin-compose")
        kotlin["status"] = "implemented"
        temp = ROOT / "adapters" / "_invalid-registry.tmp.json"
        try:
            temp.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Adapter registry is invalid"):
                validate_project.load_adapter_registry(temp)
        finally:
            temp.unlink(missing_ok=True)

    def test_modify_mode_requires_repository_source(self):
        project = copy.deepcopy(self.project)
        project["brief"]["mode"] = "modify"
        temp = ROOT / "examples" / "_invalid-modify-source.tmp.json"
        try:
            temp.write_text(json.dumps(project), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "source"):
                validate_project.validate(temp, SCHEMA)
        finally:
            temp.unlink(missing_ok=True)

    def test_modify_plan_uses_registered_adapter_but_does_not_claim_execution(self):
        project = copy.deepcopy(self.project)
        project["brief"]["mode"] = "modify"
        project["source"] = {
            "repository": "owner/field-notes",
            "base_ref": "main",
            "working_branch": "lumos/modify-notes",
        }
        validated = validate_project.validate(EXAMPLE, SCHEMA) if False else project
        temp = ROOT / "examples" / "_valid-modify.tmp.json"
        try:
            temp.write_text(json.dumps(project), encoding="utf-8")
            validated = validate_project.validate(temp, SCHEMA)
            plan = validate_project.build_plan(validated)
        finally:
            temp.unlink(missing_ok=True)
        self.assertEqual(plan["mode"], "modify")
        self.assertEqual(plan["status"], "modification_plan_available")
        self.assertEqual(plan["resolved_adapter"], "python-webview")
        self.assertTrue(plan["modification_plan_ready"])
        self.assertFalse(plan["execution_ready"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])
        self.assertTrue(any("no repository checkout/edit/commit executor" in item for item in plan["blocked_on"]))

    def test_modify_plan_blocks_kotlin_until_adapter_is_implemented(self):
        project = copy.deepcopy(self.project)
        project["brief"]["mode"] = "modify"
        project["project"]["id"] = "sample-messenger"
        project["project"]["name"] = "Sample Messenger"
        project["project"]["domain"] = "messaging"
        project["target"]["stack"] = "kotlin-compose"
        project["target"]["frontend"] = "native"
        project["target"]["backend"] = "none"
        project["source"] = {
            "repository": "owner/sample-messenger",
            "base_ref": "main",
            "working_branch": "lumos/modify-messenger",
        }
        temp = ROOT / "examples" / "_valid-kotlin-modify.tmp.json"
        try:
            temp.write_text(json.dumps(project), encoding="utf-8")
            validated = validate_project.validate(temp, SCHEMA)
            plan = validate_project.build_plan(validated)
        finally:
            temp.unlink(missing_ok=True)
        self.assertEqual(plan["status"], "adapter_unavailable")
        self.assertEqual(plan["resolved_adapter"], "kotlin-compose")
        self.assertEqual(plan["adapter_status"], "planned")
        self.assertFalse(plan["modification_plan_ready"])
        self.assertFalse(plan["execution_ready"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])

    def test_unknown_target_stack_is_rejected(self):
        project = copy.deepcopy(self.project)
        project["target"]["stack"] = "unknown-framework"
        temp = ROOT / "examples" / "_invalid-stack.tmp.json"
        try:
            temp.write_text(json.dumps(project), encoding="utf-8")
            with self.assertRaises(ValueError):
                validate_project.validate(temp, SCHEMA)
        finally:
            temp.unlink(missing_ok=True)

if __name__ == "__main__":
    unittest.main()