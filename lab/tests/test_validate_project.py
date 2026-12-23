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
        self.assertEqual(plan["adapter_status"], "implemented")
        self.assertTrue(plan["source_generation_ready"])
        self.assertIn("generate_native_kotlin_compose_scaffold", plan["planned_stages"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])

    def test_auto_stack_prefers_generic_starter_over_product_specific_adapter(self):
        project = copy.deepcopy(self.project)
        project["target"]["stack"] = "auto"
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "python-webview-starter")
        self.assertTrue(plan["source_generation_ready"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])

    def test_unknown_domain_uses_the_domain_neutral_starter_not_field_notes(self):
        project = copy.deepcopy(self.project)
        project["project"]["id"] = "inventory-manager"
        project["project"]["domain"] = "inventory"
        project["brief"]["user_goal"] = "Create an inventory management application."
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "python-webview-starter")
        self.assertEqual(plan["adapter_status"], "implemented")
        self.assertTrue(plan["source_generation_ready"])
        self.assertIn("generate_domain_neutral_webview_scaffold", plan["planned_stages"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])

    def test_python_modify_plan_exposes_only_local_reviewed_patch_execution(self):
        project = copy.deepcopy(self.project)
        project["brief"]["mode"] = "modify"
        project["source"] = {
            "repository": "owner/field-notes",
            "base_ref": "main",
            "working_branch": "lumos/notes-change",
        }
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["status"], "local_patch_execution_available")
        self.assertFalse(plan["execution_ready"])
        self.assertTrue(plan["patch_execution_ready"])
        self.assertEqual(plan["execution_mode"], "local_git_worktree_patch_only")
        self.assertEqual(plan["patch_executor"], "lab/engine/git_patch_executor.py")
        self.assertIn("create_isolated_local_git_worktree", plan["planned_stages"])
        self.assertIn("apply_reviewed_unified_diff", plan["planned_stages"])
        self.assertTrue(any("existing local clone" in item for item in plan["blocked_on"]))
        self.assertNotIn("commit", " ".join(plan["planned_stages"]))

    def test_kotlin_modify_plan_remains_blocked_without_native_patch_executor(self):
        project = copy.deepcopy(self.project)
        project["brief"]["mode"] = "modify"
        project["project"]["domain"] = "messaging"
        project["target"]["stack"] = "kotlin-compose"
        project["target"]["frontend"] = "native"
        project["target"]["backend"] = "none"
        project["source"] = {
            "repository": "owner/whatsapp-bulk",
            "base_ref": "main",
            "working_branch": "lumos/whatsapp-change",
        }
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["adapter_status"], "implemented")
        self.assertFalse(plan["execution_ready"])
        self.assertFalse(plan["patch_execution_ready"])
        self.assertEqual(plan["execution_mode"], "blocked")
        self.assertIsNone(plan["patch_executor"])

    def test_general_mobile_resolves_to_domain_neutral_webview_starter(self):
        project_path = ROOT / "examples" / "hello-lumos.project.json"
        project = validate_project.validate(project_path, SCHEMA)
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "python-webview-starter")
        self.assertEqual(plan["adapter_status"], "implemented")
        self.assertTrue(plan["source_generation_ready"])
        self.assertIn("generate_domain_neutral_webview_scaffold", plan["planned_stages"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])

    def test_adapter_registry_declares_generic_webview_starter_as_implemented(self):
        registry = validate_project.load_adapter_registry()
        adapter = next(item for item in registry["adapters"] if item["id"] == "python-webview-starter")
        self.assertEqual(adapter["status"], "implemented")
        self.assertEqual(adapter["domains"], ["*"])
        self.assertEqual(adapter["generator"], "lab/engine/generate_webview_starter.py")

    def test_web_python_stack_resolves_to_generic_web_adapter(self):
        project = copy.deepcopy(self.project)
        project["project"]["id"] = "inventory-web"
        project["project"]["domain"] = "inventory"
        project["target"].update({
            "platform": "web",
            "application_type": "web",
            "stack": "python-web",
            "frontend": "html-css-js",
            "backend": "python",
        })
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "python-web-starter")
        self.assertEqual(plan["adapter_status"], "implemented")
        self.assertTrue(plan["source_generation_ready"])
        self.assertIn("generate_domain_neutral_python_web_scaffold", plan["planned_stages"])

    def test_python_web_adapter_is_registered_as_domain_neutral(self):
        registry = validate_project.load_adapter_registry()
        adapter = next(item for item in registry["adapters"] if item["id"] == "python-web-starter")
        self.assertEqual(adapter["status"], "implemented")
        self.assertEqual(adapter["domains"], ["*"])
        self.assertEqual(adapter["platforms"], ["web"])
        self.assertEqual(adapter["generator"], "lab/engine/generate_python_web_starter.py")

    def test_adapter_registry_declares_kotlin_compose_as_implemented(self):
        registry = validate_project.load_adapter_registry()
        kotlin = next(item for item in registry["adapters"] if item["id"] == "kotlin-compose")
        self.assertEqual(kotlin["status"], "implemented")
        self.assertEqual(kotlin["domains"], ["*"])
        self.assertEqual(kotlin["generator"], "lab/engine/generate_kotlin_compose_starter.py")

    def test_adapter_registry_rejects_implemented_entry_without_generator(self):
        registry = validate_project.load_adapter_registry()
        kotlin = next(item for item in registry["adapters"] if item["id"] == "kotlin-compose")
        kotlin["generator"] = None
        temp = ROOT / "adapters" / "_invalid-registry.tmp.json"
        try:
            temp.write_text(json.dumps(registry), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Adapter registry is invalid"):
                validate_project.load_adapter_registry(temp)
        finally:
            temp.unlink(missing_ok=True)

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