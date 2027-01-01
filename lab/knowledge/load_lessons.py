#!/usr/bin/env python3
"""Print evidence-backed lab lessons relevant to a workflow or task area."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

LESSONS_FILE = Path(__file__).with_name("lessons.json")
VALID_AREAS = {
    "all", "android", "ui", "test-harness", "build", "dependencies",
    "workflow", "python", "server", "security", "lifecycle", "artifacts",
    "documentation", "generator", "contracts", "release", "emulator",
}


def load_lessons(path: Path = LESSONS_FILE) -> list[dict[str, Any]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1 or not isinstance(data.get("lessons"), list):
        raise ValueError("Unsupported or malformed lessons catalog")
    ids: set[str] = set()
    for item in data["lessons"]:
        required = {"id", "title", "areas", "status", "rule", "evidence", "regression"}
        if not required.issubset(item):
            raise ValueError(f"Lesson is missing fields: {item.get('id', '<unknown>')}")
        if item["id"] in ids:
            raise ValueError(f"Duplicate lesson id: {item['id']}")
        ids.add(item["id"])
    return data["lessons"]


def select_lessons(lessons: list[dict[str, Any]], areas: list[str]) -> list[dict[str, Any]]:
    if "all" in areas:
        return lessons
    selected = set(areas)
    return [
        item for item in lessons
        if item["status"] == "active"
        and (selected.intersection(item["areas"]) or "all" in item["areas"])
    ]


def render_summary(lessons: list[dict[str, Any]], areas: list[str]) -> str:
    lines = [
        "## Reusable Lumos App Lab lessons",
        "",
        f"Applicable areas: {', '.join(areas)}",
        "",
    ]
    if not lessons:
        lines.append("No matching lessons.")
    for item in lessons:
        lines.extend([
            f"### {item['id']} — {item['title']}",
            f"- Rule: {item['rule']}",
            f"- Regression: {item['regression']}",
            f"- Evidence: {'; '.join(item['evidence'])}",
            "",
        ])
    return "\n".join(lines).rstrip() + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--area", action="append", choices=sorted(VALID_AREAS), required=True)
    args = parser.parse_args()
    lessons = load_lessons()
    selected = select_lessons(lessons, args.area)
    summary = render_summary(selected, args.area)
    print(summary, end="")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if summary_path:
        with open(summary_path, "a", encoding="utf-8") as stream:
            stream.write(summary)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
