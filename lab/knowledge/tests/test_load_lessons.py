import json
import tempfile
import unittest
import sys
from pathlib import Path

# unittest discover -s adds the start directory, not its parent, to sys.path.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from load_lessons import load_lessons, render_summary, select_lessons


class LearningCatalogTests(unittest.TestCase):
    def test_catalog_has_unique_ids_and_required_fields(self):
        lessons = load_lessons()
        self.assertGreaterEqual(len(lessons), 10)
        self.assertEqual(len({item["id"] for item in lessons}), len(lessons))

    def test_cl043_emulator_smoke_lesson_stays_active(self):
        lessons = {item["id"]: item for item in load_lessons()}
        self.assertIn("CL-043", lessons)
        lesson = lessons["CL-043"]
        self.assertEqual(lesson["status"], "active")
        self.assertIn("emulator", lesson["areas"])
        self.assertIn("before its APK artifact is published", lesson["rule"])
        self.assertIn("no real third-party session", lesson["rule"])

    def test_selects_only_applicable_active_lessons(self):
        lessons = [
            {"id": "A", "areas": ["android"], "status": "active"},
            {"id": "B", "areas": ["python"], "status": "active"},
            {"id": "C", "areas": ["android"], "status": "closed"},
        ]
        self.assertEqual([x["id"] for x in select_lessons(lessons, ["android"])], ["A"])

    def test_all_selects_closed_lessons_too_for_audit(self):
        lessons = [
            {"id": "A", "areas": ["android"], "status": "active"},
            {"id": "B", "areas": ["ui"], "status": "closed"},
        ]
        self.assertEqual([x["id"] for x in select_lessons(lessons, ["all"])], ["A", "B"])

    def test_summary_contains_rule_regression_and_evidence(self):
        item = {
            "id": "CL-X", "title": "Example", "rule": "Do this",
            "regression": "test_example", "evidence": ["run 123"],
        }
        rendered = render_summary([item], ["android"])
        self.assertIn("Do this", rendered)
        self.assertIn("test_example", rendered)
        self.assertIn("run 123", rendered)

    def test_rejects_duplicate_ids(self):
        payload = {
            "schema_version": 1,
            "lessons": [
                {"id": "X", "title": "One", "areas": [], "status": "active",
                 "rule": "r", "evidence": [], "regression": "t"},
                {"id": "X", "title": "Two", "areas": [], "status": "active",
                 "rule": "r", "evidence": [], "regression": "t"},
            ],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "lessons.json"
            path.write_text(json.dumps(payload), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate lesson id"):
                load_lessons(path)


if __name__ == "__main__":
    unittest.main()
