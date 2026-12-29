from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENGINE = ROOT / "engine"
RUNTIME = ROOT / "adapters" / "android-webview" / "runtime"
sys.path.insert(0, str(ENGINE))
sys.path.insert(0, str(RUNTIME))


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


generator = _load("generate_android_domain", ENGINE / "generate_android_domain.py")
validate_project = _load("validate_project", ENGINE / "validate_project.py")
EXAMPLE = ROOT / "examples" / "inventory-catalog-android.project.json"


def _request(port: int, method: str, path: str, token: str | None = None, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    request = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=data, method=method)
    if data:
        request.add_header("Content-Type", "application/json")
    if token:
        request.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, json.loads(response.read())
    except urllib.error.HTTPError as exc:
        return exc.code, json.loads(exc.read() or b"{}")


class AndroidDomainGeneratorTests(unittest.TestCase):
    def test_resolution_prefers_domain_adapter_with_data_model(self):
        project = json.loads(EXAMPLE.read_text())
        plan = validate_project.build_plan(project)
        self.assertEqual(plan["resolved_adapter"], "python-webview-domain")

    def test_generated_app_serves_authenticated_crud(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "app"
            report = generator.generate(EXAMPLE, out)
            self.assertEqual(report["status"], "android_domain_application_generated")
            self.assertIn("product", report["entities"])
            js = (out / "web" / "app.js").read_text()
            self.assertIn("lumos-auth-token", js)
            self.assertIn("Authorization", js)

            server = _load("generated_domain_server", out / "server.py")
            data_dir = Path(temp) / "data"
            data_dir.mkdir()
            base = server.start_server(str(data_dir), "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
            try:
                port = int(base.rstrip("/").rsplit(":", 1)[1])
                status, _ = _request(port, "GET", "/api/product")
                self.assertEqual(status, 401)
                status, body = _request(port, "POST", "/api/product", "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef",
                                         {"name": "Widget", "quantity": 3, "unit_price": 9.5})
                self.assertEqual(status, 201, body)
                status, body = _request(port, "GET", "/api/product?q=wid", "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
                self.assertEqual(status, 200)
                self.assertEqual(len(body["items"]), 1)
                self.assertEqual(body["items"][0]["name"], "Widget")
                status, body = _request(port, "GET", "/api/health", "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")
                self.assertEqual(status, 200)
                self.assertTrue(body["ok"])
            finally:
                server.stop_server("0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef")

    def test_contract_without_data_model_is_refused(self):
        contract = json.loads((ROOT / "examples" / "hello-lumos.project.json").read_text())
        with tempfile.TemporaryDirectory() as temp:
            order = Path(temp) / "order.json"
            order.write_text(json.dumps(contract))
            with self.assertRaisesRegex(ValueError, "data_model"):
                generator.generate(order, Path(temp) / "out")


if __name__ == "__main__":
    unittest.main()
