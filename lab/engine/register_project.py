#!/usr/bin/env python3
"""Register a validated Lumos project contract in the durable local project store."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
from typing import Any

from project_store import ProjectStore
from validate_project import build_plan, validate, validate_data


def _register_validated_contract(contract: dict[str, Any], database_path: Path) -> dict[str, Any]:
    plan = build_plan(contract)
    mode = contract["brief"].get("mode", "create")
    source = contract.get("source", {})

    if mode == "modify":
        execution_ready = bool(plan.get("patch_execution_ready"))
        status = "planning" if execution_ready else "blocked"
        if execution_ready:
            stages = plan.get("planned_stages", [])
            next_action = next(
                (stage for stage in stages if stage not in {"validate_project_contract", "resolve_existing_project_adapter"}),
                "Review modification plan.",
            )
        else:
            next_action = plan["blocked_on"][0] if plan["blocked_on"] else "Review modification plan."
        failures = [{"type": "plan_blocker", "message": item} for item in plan["blocked_on"]]
    elif plan.get("source_generation_ready"):
        status = "planning"
        stages = plan.get("planned_stages", [])
        next_action = next(
            (stage for stage in stages if stage not in {"validate_project_contract", "resolve_stack_and_dependencies"}),
            "Review generated plan.",
        )
        failures = []
    else:
        status = "blocked"
        next_action = plan["blocked_on"][0] if plan["blocked_on"] else "Select a supported adapter."
        failures = [{"type": "plan_blocker", "message": item} for item in plan["blocked_on"]]

    record = {
        "project_id": contract["project"]["id"],
        "name": contract["project"]["name"],
        "repository": source.get("repository"),
        "branch": source.get("working_branch") or source.get("base_ref"),
        "contract_version": 1,
        "adapter_id": plan.get("resolved_adapter"),
        "status": status,
        "current_task": contract["brief"]["user_goal"],
        "next_action": next_action,
        "approvals": [],
        "known_failures": failures,
    }
    store = ProjectStore(database_path)
    store.create_project(record)
    store.record_event(
        record["project_id"],
        "contract_registered",
        {
            "mode": mode,
            "plan_status": plan["status"],
            "adapter_id": plan.get("resolved_adapter"),
            "adapter_status": plan.get("adapter_status"),
            "blocked_on": plan.get("blocked_on", []),
        },
    )
    return store.resume_project(record["project_id"])


def register_project_data(contract: dict[str, Any], database_path: Path) -> dict[str, Any]:
    """Validate and register a contract object received from a trusted caller."""
    lab_root = Path(__file__).resolve().parents[1]
    validated = validate_data(contract, lab_root / "PROJECT_SPEC.schema.json")
    return _register_validated_contract(validated, database_path)


def register_project(project_path: Path, database_path: Path) -> dict[str, Any]:
    """Validate and register a contract read from a JSON file."""
    lab_root = Path(__file__).resolve().parents[1]
    contract = validate(project_path, lab_root / "PROJECT_SPEC.schema.json")
    return _register_validated_contract(contract, database_path)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to a validated Lumos project contract.")
    parser.add_argument(
        "--database",
        type=Path,
        default=Path(os.environ.get(
            "LUMOS_PROJECT_DB",
            str(Path.home() / ".local" / "share" / "lumos-app-lab" / "projects.sqlite3"),
        )),
        help="SQLite project database path.",
    )
    args = parser.parse_args()
    try:
        result = register_project(args.project, args.database)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except ValueError as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
