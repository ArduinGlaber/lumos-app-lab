from __future__ import annotations

import difflib
import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))
from generate_data_web import generate
from git_patch_executor import execute_patch


class FactoryBlock3EndToEndTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.contract_path = ROOT / "examples" / "inventory-catalog-web.project.json"

    def tearDown(self):
        self.temp.cleanup()

    def _load_generated_server(self, path: Path, name: str):
        spec = importlib.util.spec_from_file_location(name, path)
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        return module

    def test_natural_language_inventory_brief_generates_a_working_domain_neutral_app(self):
        # This fixture is the reviewed contract derived from the NL brief:
        # "Build an inventory catalog to add, search, update and remove products,
        # track quantities and prices, and mark products active/inactive."
        output = self.root / "generated-inventory"
        report = generate(self.contract_path, output)
        self.assertEqual(report["status"], "generic_crud_application_generated")
        self.assertEqual(report["adapter_id"], "python-web-crud")
        self.assertIn("SQLite persistence", report["implemented_capabilities"])
        self.assertTrue((output / "server.py").is_file())
        self.assertTrue((output / "web" / "app.js").is_file())
        self.assertTrue((output / "generation-report.json").is_file())

        server = self._load_generated_server(output / "server.py", "block3_generated_inventory")
        status, created = server.dispatch("POST", "/api/product", {}, {
            "name": "Field notebook", "description": "A5 paper notebook",
            "sku": "NB-A5", "quantity": 12, "unit_price": 4.5, "active": True,
        })
        self.assertEqual(status, 201)
        record_id = created["item"]["id"]
        status, listing = server.dispatch("GET", "/api/product", {"q": ["notebook"]}, None)
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["items"]), 1)
        status, updated = server.dispatch("PUT", f"/api/product/{record_id}", {}, {"quantity": 9})
        self.assertEqual(status, 200)
        self.assertEqual(updated["item"]["quantity"], 9)
        status, deleted = server.dispatch("DELETE", f"/api/product/{record_id}", {}, None)
        self.assertEqual(status, 200)
        self.assertTrue(deleted["deleted"])

    def test_existing_generated_app_receives_a_reviewed_functional_patch_without_regression(self):
        generated = self.root / "client-repository"
        generate(self.contract_path, generated)
        subprocess.run(["git", "init", "-b", "main"], cwd=generated, check=True, capture_output=True, text=True)
        subprocess.run(["git", "add", "--all"], cwd=generated, check=True, capture_output=True, text=True)
        subprocess.run([
            "git", "-c", "user.name=Lumos test", "-c", "user.email=lumos-test@example.invalid",
            "commit", "-m", "Initial generated inventory application",
        ], cwd=generated, check=True, capture_output=True, text=True)
        base_commit = subprocess.run(
            ["git", "rev-parse", "HEAD"], cwd=generated, check=True, capture_output=True, text=True
        ).stdout.strip()

        server_path = generated / "server.py"
        before = server_path.read_text(encoding="utf-8")
        anchor = '    entity = next((item for item in MODEL["entities"] if item["id"] == parts[1]), None)\n'
        feature = (
            '    if parts == ["api", "summary"] and method == "GET":\n'
            '        with closing(connect()) as db, db:\n'
            '            row = db.execute("SELECT COUNT(*), COALESCE(SUM(quantity), 0) FROM records_product").fetchone()\n'
            '            return 200, {"product_count": row[0], "units_in_stock": row[1]}\n'
        )
        self.assertIn(anchor, before)
        after = before.replace(anchor, feature + anchor, 1)
        diff = "diff --git a/server.py b/server.py\n" + "".join(difflib.unified_diff(
            before.splitlines(keepends=True), after.splitlines(keepends=True),
            fromfile="a/server.py", tofile="b/server.py",
        ))
        patch_path = self.root / "inventory-summary.patch"
        patch_path.write_text(diff, encoding="utf-8")

        worktree = self.root / "isolated-worktree"
        result = execute_patch(
            generated, "main", "lumos/block3-inventory-summary", worktree, patch_path
        )
        self.assertEqual(result["status"], "patch_applied_uncommitted")
        self.assertEqual(result["base_commit"], base_commit)
        self.assertEqual(result["changed_files"], ["server.py"])
        self.assertFalse(result["committed"])
        self.assertFalse(result["pushed"])

        modified = self._load_generated_server(worktree / "server.py", "block3_modified_inventory")
        status, created = modified.dispatch("POST", "/api/product", {}, {
            "name": "Desk lamp", "description": "LED lamp", "sku": "LAMP-01",
            "quantity": 5, "unit_price": 18.0, "active": True,
        })
        self.assertEqual(status, 201)
        record_id = created["item"]["id"]
        status, summary = modified.dispatch("GET", "/api/summary", {}, None)
        self.assertEqual(status, 200)
        self.assertEqual(summary, {"product_count": 1, "units_in_stock": 5})

        # Existing behavior remains intact after the functional change.
        status, listing = modified.dispatch("GET", "/api/product", {}, None)
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["items"]), 1)
        status, updated = modified.dispatch("PUT", f"/api/product/{record_id}", {}, {"quantity": 7})
        self.assertEqual(status, 200)
        status, summary = modified.dispatch("GET", "/api/summary", {}, None)
        self.assertEqual(summary, {"product_count": 1, "units_in_stock": 7})
        status, deleted = modified.dispatch("DELETE", f"/api/product/{record_id}", {}, None)
        self.assertEqual(status, 200)
        status, summary = modified.dispatch("GET", "/api/summary", {}, None)
        self.assertEqual(summary, {"product_count": 0, "units_in_stock": 0})

        original_branch = subprocess.run(
            ["git", "branch", "--show-current"], cwd=generated, check=True, capture_output=True, text=True
        ).stdout.strip()
        original_status = subprocess.run(
            ["git", "status", "--porcelain"], cwd=generated, check=True, capture_output=True, text=True
        ).stdout.strip()
        self.assertEqual(original_branch, "main")
        self.assertEqual(original_status, "")
        self.assertEqual(
            subprocess.run(["git", "rev-parse", "HEAD"], cwd=generated, check=True, capture_output=True, text=True).stdout.strip(),
            base_commit,
        )


if __name__ == "__main__":
    unittest.main()
