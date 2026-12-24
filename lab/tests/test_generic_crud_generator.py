from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
sys.path.insert(0, str(ENGINE))
from generate_data_web import generate, validate_model
from validate_project import build_plan, validate_data


class GenericCrudGeneratorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.contract = {
            "schema_version": 1,
            "project": {"id": "library-catalog", "name": "Library Catalog", "description": "Manage books", "domain": "library"},
            "brief": {"user_goal": "Manage a catalog of books and their availability.", "mode": "create"},
            "target": {"platform": "web", "application_type": "web", "stack": "python-web", "frontend": "html-css-js", "backend": "python"},
            "requirements": [{"id": "BOOKS", "description": "Create and manage book records", "kind": "functional", "priority": "P0"}],
            "acceptance": [{"id": "AC-01", "given": "the catalog is open", "when": "a book is added", "then": "the book is persisted"}],
            "privacy": {"data_classification": "internal", "real_data_allowed_in_ci": False},
            "data_model": {"entities": [{"id": "book", "name": "Book", "plural_name": "Books", "fields": [
                {"id": "title", "label": "Title", "type": "text", "required": True, "searchable": True},
                {"id": "author", "label": "Author", "type": "text", "required": True, "searchable": True},
                {"id": "year", "label": "Year", "type": "integer"},
                {"id": "available", "label": "Available", "type": "boolean"}
            ]}]}
        }

    def tearDown(self):
        self.temp.cleanup()

    def test_web_contract_resolves_generic_crud_adapter(self):
        schema = ROOT / "PROJECT_SPEC.schema.json"
        path = self.root / "project.json"
        path.write_text(json.dumps(self.contract), encoding="utf-8")
        from validate_project import validate
        project = validate(path, schema)
        plan = build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "python-web-crud")
        self.assertTrue(plan["source_generation_ready"])

    def test_generates_crud_project_and_api_crud_persists_sqlite(self):
        path = self.root / "project.json"
        path.write_text(json.dumps(self.contract), encoding="utf-8")
        output = self.root / "generated"
        report = generate(path, output)
        self.assertEqual(report["status"], "generic_crud_application_generated")
        self.assertTrue((output / "server.py").is_file())
        self.assertTrue((output / "web" / "app.js").is_file())
        self.assertTrue((output / "generation-report.json").is_file())

        spec = importlib.util.spec_from_file_location("generated_server", output / "server.py")
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        status, created = module.dispatch("POST", "/api/book", {}, {
            "title": "The Dispossessed", "author": "Ursula K. Le Guin", "year": 1974, "available": True
        })
        self.assertEqual(status, 201)
        record_id = created["item"]["id"]
        status, listing = module.dispatch("GET", "/api/book", {"q": ["ursula"]}, None)
        self.assertEqual(status, 200)
        self.assertEqual(len(listing["items"]), 1)
        status, updated = module.dispatch("PUT", f"/api/book/{record_id}", {}, {"available": False})
        self.assertEqual(status, 200)
        self.assertEqual(updated["item"]["available"], 0)
        status, deleted = module.dispatch("DELETE", f"/api/book/{record_id}", {}, None)
        self.assertEqual(status, 200)
        status, listing = module.dispatch("GET", "/api/book", {}, None)
        self.assertEqual(listing["items"], [])


    def test_generated_http_server_serves_ui_and_real_crud_requests(self):
        from threading import Thread
        from urllib.request import Request, urlopen
        path = self.root / "project.json"
        path.write_text(json.dumps(self.contract), encoding="utf-8")
        output = self.root / "http-generated"
        generate(path, output)
        spec = importlib.util.spec_from_file_location("generated_http_server", output / "server.py")
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        server = module.ThreadingHTTPServer(("127.0.0.1", 0), module.Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"
        try:
            with urlopen(base + "/", timeout=3) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(b"app.js", response.read())
            with urlopen(base + "/project-model.json", timeout=3) as response:
                self.assertEqual(json.load(response)["project"]["id"], "library-catalog")
            request = Request(base + "/api/book", data=json.dumps({
                "title": "A Wizard of Earthsea", "author": "Ursula K. Le Guin"
            }).encode(), headers={"Content-Type": "application/json"}, method="POST")
            with urlopen(request, timeout=3) as response:
                created = json.load(response)
                self.assertEqual(response.status, 201)
            with urlopen(base + "/api/book?q=earthsea", timeout=3) as response:
                listing = json.load(response)
                self.assertEqual(len(listing["items"]), 1)
                record_id = listing["items"][0]["id"]
            update = Request(base + f"/api/book/{record_id}", data=b'{"year":1968}', headers={"Content-Type":"application/json"}, method="PUT")
            with urlopen(update, timeout=3) as response:
                self.assertEqual(json.load(response)["item"]["year"], 1968)
            delete = Request(base + f"/api/book/{record_id}", data=b"{}", headers={"Content-Type":"application/json"}, method="DELETE")
            with urlopen(delete, timeout=3) as response:
                self.assertTrue(json.load(response)["deleted"])
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=3)

    def test_rejects_invalid_entity_or_field_identifiers(self):
        model = json.loads(json.dumps(self.contract["data_model"]))
        model["entities"][0]["id"] = "book; DROP TABLE records_book"
        with self.assertRaisesRegex(ValueError, "Invalid or duplicate entity"):
            validate_model(model)

    def test_rejects_unknown_fields_and_wrong_types(self):
        path = self.root / "project.json"
        path.write_text(json.dumps(self.contract), encoding="utf-8")
        output = self.root / "generated"
        generate(path, output)
        spec = importlib.util.spec_from_file_location("generated_server_validation", output / "server.py")
        module = importlib.util.module_from_spec(spec)
        assert spec.loader is not None
        spec.loader.exec_module(module)
        with self.assertRaisesRegex(ValueError, "Unknown fields"):
            module.dispatch("POST", "/api/book", {}, {"title": "x", "unknown": "y"})
        with self.assertRaisesRegex(ValueError, "must be an integer"):
            module.dispatch("POST", "/api/book", {}, {"title": "x", "author": "y", "year": "1974"})

    def test_web_target_requires_a_data_model(self):
        invalid = json.loads(json.dumps(self.contract))
        invalid.pop("data_model")
        with self.assertRaisesRegex(ValueError, "data_model"):
            validate_data(invalid, ROOT / "PROJECT_SPEC.schema.json")


if __name__ == "__main__":
    unittest.main()
