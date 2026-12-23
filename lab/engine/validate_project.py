#!/usr/bin/env python3
"""Validate a Lumos project contract and emit a deterministic build-plan draft."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
from typing import Any
from jsonschema import Draft202012Validator

def load_json(path: Path) -> dict[str, Any]:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise ValueError(f"Cannot read JSON project contract {path}: {exc}") from exc
    if not isinstance(value, dict):
        raise ValueError("Project contract root must be a JSON object.")
    return value

def validate(project_path: Path, schema_path: Path) -> dict[str, Any]:
    project = load_json(project_path)
    schema = load_json(schema_path)
    errors = sorted(Draft202012Validator(schema).iter_errors(project), key=lambda e: list(e.absolute_path))
    if errors:
        details = []
        for error in errors:
            location = ".".join(str(part) for part in error.absolute_path) or "$"
            details.append(f"{location}: {error.message}")
        raise ValueError("Project contract is invalid:\n- " + "\n- ".join(details))
    for collection in ("requirements", "acceptance"):
        ids = [item["id"] for item in project[collection]]
        if len(ids) != len(set(ids)):
            raise ValueError(f"{collection} contains duplicate IDs.")
    return project

def build_plan(project: dict[str, Any]) -> dict[str, Any]:
    target = project["target"]
    requested_stack = target.get("stack", "auto")
    if requested_stack == "auto":
        resolved_adapter = "python-webview" if target["platform"] == "android" else "python-web-source"
    else:
        resolved_adapter = requested_stack
    android_target = target["platform"] == "android"
    mode = project["brief"]["mode"]

    if mode == "modify":
        stages = [
            "inspect_existing_repository",
            "map_architecture_and_dependencies",
            "analyze_change_impact",
            "preserve_existing_tests",
            "apply_minimal_approved_changes",
            "run_targeted_and_regression_tests",
        ]
        if android_target:
            stages.extend(["run_static_analysis", "build_debug_apk", "validate_apk_artifact"])
        else:
            stages.append("validate_target_platform_artifact")
        stages.append("publish_source_and_evidence")
        return {
            "plan_version": 1,
            "mode": "modify",
            "status": "existing_project_modification_plan",
            "generation_ready": False,
            "source_generation_ready": False,
            "modification_plan_ready": True,
            "execution_mode": "repository_native_workflow_with_review",
            "project_id": project["project"]["id"],
            "project_name": project["project"]["name"],
            "goal": project["brief"]["user_goal"],
            "source": project["source"],
            "target": target,
            "requirements": project["requirements"],
            "acceptance": project["acceptance"],
            "privacy": project["privacy"],
            "requested_stack": requested_stack,
            "resolved_adapter": resolved_adapter,
            "ui_strategy": target.get("frontend", "html-css-js"),
            "logic_language": target.get("backend", "python"),
            "planned_stages": stages,
            "blocked_on": [
                "Lumos provides the modification contract and plan; repository edits and platform builds run in the target repository workflow and require review."
            ]
        }

    stages = [
        "resolve_stack_and_dependencies",
        "generate_python_web_source",
        "run_unit_and_static_checks",
    ]
    blockers = []
    if android_target:
        stages.extend(["build_debug_apk", "run_android_emulator_tests"])
        blockers.extend([
            "Android Python/WebView adapter is a prototype and must pass reproducible build and emulator validation.",
            "Functional UI tests and physical-device acceptance remain mandatory for Android delivery."
        ])
    else:
        stages.append("package_web_source_archive")
        blockers.append("A dedicated deployment/desktop packaging adapter is not implemented yet.")
    stages.append("publish_source_and_evidence")
    return {
        "plan_version": 1,
        "mode": "create",
        "status": "source_generation_available",
        "generation_ready": False,
        "source_generation_ready": True,
        "project_id": project["project"]["id"],
        "project_name": project["project"]["name"],
        "goal": project["brief"]["user_goal"],
        "target": target,
        "requirements": project["requirements"],
        "acceptance": project["acceptance"],
        "privacy": project["privacy"],
        "requested_stack": requested_stack,
        "resolved_adapter": resolved_adapter,
        "ui_strategy": target.get("frontend", "html-css-js"),
        "logic_language": target.get("backend", "python"),
        "planned_stages": stages,
        "blocked_on": blockers
    }

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to a project contract JSON file.")
    parser.add_argument("--schema", type=Path, default=Path(__file__).resolve().parents[1] / "PROJECT_SPEC.schema.json")
    parser.add_argument("--plan-out", type=Path, help="Optional path for the normalized build plan.")
    args = parser.parse_args()
    try:
        project = validate(args.project, args.schema)
        plan = build_plan(project)
        rendered = json.dumps(plan, indent=2, ensure_ascii=False) + "\n"
        if args.plan_out:
            args.plan_out.parent.mkdir(parents=True, exist_ok=True)
            args.plan_out.write_text(rendered, encoding="utf-8")
        print(f"VALID: {project['project']['id']} | {len(project['requirements'])} requirements | {len(project['acceptance'])} acceptance criteria")
        if args.plan_out:
            print(f"PLAN: {args.plan_out}")
        return 0
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 2

if __name__ == "__main__":
    raise SystemExit(main())
