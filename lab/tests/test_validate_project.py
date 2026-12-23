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

    def _validate_temp(self, project):
        temp = ROOT / "examples" / "_contract-test.tmp.json"
        try:
            temp.write_text(json.dumps(project), encoding="utf-8")
            return validate_project.validate(temp, SCHEMA)
        finally:
            temp.unlink(missing_ok=True)

    def test_example_contract_is_valid(self):
        result = validate_project.validate(EXAMPLE, SCHEMA)
        self.assertEqual(result["project"]["id"], "field-notes")

    def test_create_plan_is_explicitly_not_generation_ready(self):
        plan = validate_project.build_plan(self.project)
        self.assertEqual(plan["status"], "source_generation_available")
        self.assertTrue(plan["source_generation_ready"])
        self.assertEqual(plan["resolved_adapter"], "python-webview")
        self.assertFalse(plan["generation_ready"])
        self.assertIn("generate_python_web_source", plan["planned_stages"])

    def test_modify_existing_kotlin_project_plan(self):
        project = copy.deepcopy(self.project)
        project["brief"]["mode"] = "modify"
        project["source"] = {"repository": "ArduinGlaber/WhatsApp-bulk-imagen-", "base_ref": "main"}
        project["target"].update({"stack": "kotlin-compose", "frontend": "native", "backend": "none"})
        validated = self._validate_temp(project)
        plan = validate_project.build_plan(validated)
        self.assertEqual(plan["status"], "existing_project_modification_plan")
        self.assertEqual(plan["resolved_adapter"], "kotlin-compose")
        self.assertTrue(plan["modification_plan_ready"])
        self.assertFalse(plan["source_generation_ready"])
        self.assertIn("inspect_existing_repository", plan["planned_stages"])
        self.assertIn("run_targeted_and_regression_tests", plan["planned_stages"])
        self.assertNotIn("generate_python_web_source", plan["planned_stages"])

    def test_modify_mode_requires_source_repository(self):
        project = copy.deepcopy(self.project)
        project["brief"]["mode"] = "modify"
        with self.assertRaisesRegex(ValueError, "source"):
            self._validate_temp(project)

    def test_real_data_in_ci_is_rejected(self):
        project = copy.deepcopy(self.project)
        project["privacy"]["real_data_allowed_in_ci"] = True
        with self.assertRaisesRegex(ValueError, "real_data_allowed_in_ci"):
            self._validate_temp(project)

    def test_duplicate_requirement_ids_are_rejected(self):
        project = copy.deepcopy(self.project)
        project["requirements"].append(copy.deepcopy(project["requirements"][0]))
        with self.assertRaisesRegex(ValueError, "duplicate IDs"):
            self._validate_temp(project)

    def test_unknown_target_stack_is_rejected(self):
        project = copy.deepcopy(self.project)
        project["target"]["stack"] = "unknown-framework"
        with self.assertRaises(ValueError):
            self._validate_temp(project)

if __name__ == "__main__":
    unittest.main()
