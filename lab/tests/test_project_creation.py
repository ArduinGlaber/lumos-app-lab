from __future__ import annotations

import copy
import json
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
import sys
sys.path.insert(0, str(ENGINE))

from project_creation import create_project_from_spec, create_project_tool_definition
from project_store import ProjectStore


class ProjectCreationToolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.database = self.root / "workspace.sqlite3"
        self.workspace = self.root / "projects"
        source = ROOT / "examples" / "hello-lumos.project.json"
        self.contract = json.loads(source.read_text(encoding="utf-8"))
        self.contract["project"]["id"] = "inventory-manager"
        self.contract["project"]["name"] = "Inventory Manager"
        self.contract["project"]["domain"] = "inventory"
        self.contract["brief"]["user_goal"] = "Create an inventory management application."
        self.contract["target"]["stack"] = "auto"

    def tearDown(self):
        self.temp.cleanup()

    def test_tool_definition_exposes_only_the_project_creation_action(self):
        tools = create_project_tool_definition()
        self.assertEqual(len(tools), 1)
        function = tools[0]["function"]
        self.assertEqual(function["name"], "create_project_from_spec")
        self.assertIn("project_spec", function["parameters"]["properties"])
        self.assertEqual(function["parameters"]["required"], ["project_spec"])
        self.assertEqual(function["parameters"]["properties"]["project_spec"]["properties"]["brief"]["properties"]["mode"], {"const": "create"})

    def test_creates_and_versions_a_project_for_an_unrelated_domain(self):
        result = create_project_from_spec(self.contract, self.database, self.workspace)
        output = Path(result["workspace_path"])
        self.assertEqual(result["status"], "created")
        self.assertEqual(result["adapter_id"], "python-webview-starter")
        self.assertEqual(result["branch"], "main")
        self.assertTrue((output / "server.py").is_file())
        self.assertTrue((output / "project.json").is_file())
        self.assertTrue((output / "generation-report.json").is_file())
        self.assertTrue((output / "web" / "index.html").is_file())

        saved_contract = json.loads((output / "project.json").read_text(encoding="utf-8"))
        self.assertEqual(saved_contract["project"]["domain"], "inventory")

        import subprocess
        head = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=output, capture_output=True, text=True, check=True
        ).stdout.strip()
        self.assertEqual(head, result["commit_sha"])
        status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=output, capture_output=True, text=True, check=True
        ).stdout.strip()
        self.assertEqual(status, "")

        store = ProjectStore(self.database)
        project = store.get_project("inventory-manager")
        self.assertEqual(project["status"], "active")
        self.assertEqual(project["repository"], str(output))
        self.assertEqual(project["commit_sha"], head)
        self.assertEqual(project["adapter_id"], "python-webview-starter")
        evidence = store.evidence_for("inventory-manager")
        self.assertEqual({item["kind"] for item in evidence}, {"test", "artifact"})
        self.assertTrue(all(item["source_commit"] == head for item in evidence))

    def test_creates_a_python_web_sqlite_project_for_an_unrelated_domain(self):
        contract = copy.deepcopy(self.contract)
        contract["project"]["id"] = "inventory-web"
        contract["project"]["name"] = "Inventory Web"
        contract["project"]["domain"] = "inventory"
        contract["brief"]["user_goal"] = "Create an inventory management website."
        contract["target"].update({
            "platform": "web",
            "application_type": "web",
            "stack": "python-web",
            "frontend": "html-css-js",
            "backend": "python",
        })
        result = create_project_from_spec(contract, self.database, self.workspace)
        output = Path(result["workspace_path"])
        self.assertEqual(result["status"], "created")
        self.assertEqual(result["adapter_id"], "python-web-starter")
        self.assertTrue((output / "server.py").is_file())
        self.assertTrue((output / "web" / "index.html").is_file())
        self.assertTrue((output / ".gitignore").is_file())
        project = ProjectStore(self.database).get_project("inventory-web")
        self.assertEqual(project["adapter_id"], "python-web-starter")
        self.assertEqual(project["status"], "active")
        self.assertEqual(project["commit_sha"], result["commit_sha"])

    def test_unsupported_flutter_stack_is_registered_as_blocked_without_source(self):
        contract = copy.deepcopy(self.contract)
        contract["project"]["id"] = "native-messenger"
        contract["project"]["name"] = "Native Messenger"
        contract["project"]["domain"] = "messaging"
        contract["target"]["stack"] = "flutter"
        contract["target"]["frontend"] = "native"
        contract["target"]["backend"] = "none"

        result = create_project_from_spec(contract, self.database, self.workspace)
        self.assertEqual(result["status"], "blocked")
        self.assertIsNone(result["adapter_id"])
        self.assertFalse((self.workspace / "native-messenger").exists())
        project = ProjectStore(self.database).get_project("native-messenger")
        self.assertEqual(project["status"], "blocked")
        self.assertTrue(project["known_failures"])

    def test_creates_and_versions_a_native_kotlin_compose_project(self):
        contract = json.loads(
            (ROOT / "examples" / "generic-kotlin-compose.project.json").read_text(encoding="utf-8")
        )
        result = create_project_from_spec(contract, self.database, self.workspace)
        output = Path(result["workspace_path"])
        self.assertEqual(result["status"], "created")
        self.assertEqual(result["adapter_id"], "kotlin-compose")
        self.assertTrue((output / "settings.gradle.kts").is_file())
        self.assertTrue((output / "app" / "build.gradle.kts").is_file())
        self.assertTrue((output / "generation-report.json").is_file())
        project = ProjectStore(self.database).get_project("generic-native-android")
        self.assertEqual(project["adapter_id"], "kotlin-compose")
        self.assertEqual(project["status"], "active")
        evidence = ProjectStore(self.database).evidence_for("generic-native-android")
        self.assertTrue(any(item["status"] == "partial" for item in evidence))

    def test_product_specific_notes_adapter_is_not_used_as_generic_creation_fallback(self):
        contract = copy.deepcopy(self.contract)
        contract["project"]["id"] = "notes-request"
        contract["project"]["name"] = "Notes Request"
        contract["project"]["domain"] = "local-notes"
        contract["target"]["stack"] = "python-webview"
        result = create_project_from_spec(contract, self.database, self.workspace)
        self.assertEqual(result["status"], "blocked")
        self.assertIn("product-specific", result["message"])
        self.assertFalse((self.workspace / "notes-request").exists())
        self.assertEqual(
            ProjectStore(self.database).get_project("notes-request")["status"],
            "blocked",
        )

    def test_embedded_credentials_are_rejected_before_any_files_are_created(self):
        contract = copy.deepcopy(self.contract)
        contract["brief"]["user_goal"] = (
            "Create an inventory application with api_key=abcdefghijklmnopqrstuvwxyz123456."
        )
        with self.assertRaisesRegex(ValueError, "Possible credential detected"):
            create_project_from_spec(contract, self.database, self.workspace)
        self.assertFalse((self.workspace / "inventory-manager").exists())

    def test_tool_rejects_modification_contracts(self):
        contract = copy.deepcopy(self.contract)
        contract["brief"]["mode"] = "modify"
        contract["source"] = {"repository": "owner/project", "base_ref": "main"}
        with self.assertRaisesRegex(ValueError, "only contracts with brief.mode='create'"):
            create_project_from_spec(contract, self.database, self.workspace)

    def test_existing_output_is_never_overwritten(self):
        create_project_from_spec(self.contract, self.database, self.workspace)
        output = self.workspace / "inventory-manager"
        marker = output / "keep.txt"
        marker.write_text("preserve", encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "already registered"):
            create_project_from_spec(self.contract, self.database, self.workspace)
        self.assertEqual(marker.read_text(encoding="utf-8"), "preserve")


if __name__ == "__main__":
    unittest.main()
