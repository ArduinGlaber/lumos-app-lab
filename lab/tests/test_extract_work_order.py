from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "extract_work_order", ROOT / "engine" / "extract_work_order.py"
)
module = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules["extract_work_order"] = module
SPEC.loader.exec_module(module)


class ExtractWorkOrderTests(unittest.TestCase):
    def test_raw_json(self):
        self.assertEqual(module.extract('{"project": {"id": "x"}}'), {"project": {"id": "x"}})

    def test_fenced_json_inside_issue_body(self):
        body = "### Orden\n\n```json\n{\"project\": {\"id\": \"y\"}}\n```\n\nGracias"
        self.assertEqual(module.extract(body), {"project": {"id": "y"}})

    def test_rejects_non_object(self):
        with self.assertRaises(ValueError):
            module.extract("[1, 2, 3]")

    def test_rejects_garbage(self):
        with self.assertRaises(ValueError):
            module.extract("esto no es json")


if __name__ == "__main__":
    unittest.main()
