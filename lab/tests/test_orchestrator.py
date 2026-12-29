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


def _load(name: str):
    spec = importlib.util.spec_from_file_location(name, ENGINE / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


spi = _load("adapter_spi")
orchestrator = _load("orchestrator")
EXAMPLE = ROOT / "examples" / "hello-lumos.project.json"


class AdapterSpiTests(unittest.TestCase):
    def test_every_implemented_adapter_is_executable(self):
        for adapter in spi.load_adapters().values():
            if adapter.status == "implemented":
                self.assertIsNotNone(adapter.generate, adapter.id)
                self.assertTrue(adapter.implemented, adapter.id)

    def test_planned_adapter_is_not_executable(self):
        adapter = spi.get_adapter("kotlin-compose")
        self.assertIsNotNone(adapter)
        self.assertFalse(adapter.implemented)

    def test_unknown_adapter_resolves_to_none(self):
        self.assertIsNone(spi.get_adapter("does-not-exist"))
        self.assertIsNone(spi.get_adapter(None))


class OrchestratorTests(unittest.TestCase):
    def test_approved_order_generates_with_evidence(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            manifest = orchestrator.run_work_order(EXAMPLE, out, approved=True)
            self.assertEqual(manifest["status"], "generated")
            self.assertEqual(manifest["adapter_id"], "python-webview-starter")
            self.assertTrue((out / "evidence-manifest.json").exists())
            self.assertIn("server.py", manifest["generated_files"])
            self.assertTrue(all(c["status"] in ("passed", "skipped") for c in manifest["verification"]))

    def test_without_approval_nothing_is_generated(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            manifest = orchestrator.run_work_order(EXAMPLE, out, approved=False)
            self.assertEqual(manifest["status"], "awaiting_approval")
            self.assertFalse((out / "server.py").exists())

    def test_planned_stack_is_honestly_blocked(self):
        contract = json.loads(EXAMPLE.read_text())
        contract = copy.deepcopy(contract)
        contract["target"] = {
            "platform": "android",
            "application_type": "mobile",
            "stack": "kotlin-compose",
            "frontend": "native",
            "backend": "none",
            "min_android_api": 30,
        }
        with tempfile.TemporaryDirectory() as temp:
            order = Path(temp) / "order.json"
            order.write_text(json.dumps(contract))
            manifest = orchestrator.run_work_order(order, Path(temp) / "out", approved=True)
            self.assertEqual(manifest["status"], "blocked")
            self.assertTrue(manifest["blockers"])

    def test_invalid_contract_is_blocked_not_repaired(self):
        with tempfile.TemporaryDirectory() as temp:
            order = Path(temp) / "order.json"
            order.write_text('{"schema_version": 1}')
            manifest = orchestrator.run_work_order(order, Path(temp) / "out", approved=True)
            self.assertEqual(manifest["status"], "blocked")
            self.assertEqual(manifest["stages"][0]["stage"], "validate")


if __name__ == "__main__":
    unittest.main()
