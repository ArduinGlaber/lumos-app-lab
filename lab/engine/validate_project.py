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

def validate_data(project: dict[str, Any], schema_path: Path) -> dict[str, Any]:
    if not isinstance(project, dict):
        raise ValueError("Project contract root must be a JSON object.")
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

def validate(project_path: Path, schema_path: Path) -> dict[str, Any]:
    return validate_data(load_json(project_path), schema_path)

def load_adapter_registry(registry_path: Path | None = None) -> dict[str, Any]:
    path = registry_path or Path(__file__).resolve().parents[1] / "adapters" / "registry.json"
    registry = load_json(path)
    schema_path = path.with_name("ADAPTER.schema.json")
    schema = load_json(schema_path)
    errors = sorted(Draft202012Validator(schema).iter_errors(registry), key=lambda e: list(e.absolute_path))
    if errors:
        details = []
        for error in errors:
            location = ".".join(str(part) for part in error.absolute_path) or "$"
            details.append(f"{location}: {error.message}")
        raise ValueError("Adapter registry is invalid:\n- " + "\n- ".join(details))
    ids = [item.get("id") for item in registry["adapters"]]
    if any(not isinstance(value, str) or not value for value in ids) or len(ids) != len(set(ids)):
        raise ValueError("Adapter registry contains missing or duplicate adapter IDs.")
    return registry

def resolve_adapter(project: dict[str, Any], registry: dict[str, Any]) -> dict[str, Any] | None:
    target = project["target"]
    requested_stack = target.get("stack", "auto")
    domain = project["project"].get("domain")
    candidates = []
    for adapter in registry["adapters"]:
        if requested_stack != "auto" and adapter.get("stack") != requested_stack:
            continue
        if target["platform"] not in adapter.get("platforms", []):
            continue
        domains = adapter.get("domains", [])
        if domain not in domains and "*" not in domains:
            continue
        if target.get("frontend", "html-css-js") not in adapter.get("frontends", []):
            continue
        if target.get("backend", "python") not in adapter.get("backends", []):
            continue
        candidates.append(adapter)
    if not candidates:
        return None
    # For automatic stack selection, prefer the domain-neutral adapter so
    # one product-specific adapter cannot become the default for unrelated apps.
    # An explicitly selected stack may still prefer its exact domain adapter.
    has_data_model = bool(project.get("data_model"))
    has_quote_model = bool(project.get("quote_model"))
    candidates.sort(key=lambda item: (
        item.get("status") != "implemented",
        # A quote_model contract needs the quote generator, not CRUD.
        has_quote_model and "quote-catalogs" not in item.get("capabilities", []),
        # A contract with a data_model needs a domain generator, not a scaffold.
        has_data_model and "contract-driven-entities" not in item.get("capabilities", []),
        ("*" in item.get("domains", [])) != (requested_stack == "auto"),
    ))
    return candidates[0]

def build_plan(project: dict[str, Any], registry_path: Path | None = None) -> dict[str, Any]:
    target = project["target"]
    requested_stack = target.get("stack", "auto")
    registry = load_adapter_registry(registry_path)
    adapter = resolve_adapter(project, registry)
    mode = project["brief"].get("mode", "create")
    if mode == "modify":
        source_ready = bool(adapter and adapter.get("status") == "implemented" and adapter.get("generator"))
        patch_executor = adapter.get("patch_executor") if adapter else None
        patch_ready = bool(source_ready and patch_executor)
        resolved_adapter = adapter["id"] if adapter else None
        adapter_status = adapter["status"] if adapter else "unsupported"
        blockers = []
        stages = ["validate_project_contract", "resolve_existing_project_adapter"]
        if source_ready:
            stages.extend([
                "inspect_existing_repository",
                "map_architecture_and_dependencies",
                "analyze_change_impact",
                "preserve_existing_tests",
                "prepare_minimal_change_proposal",
            ])
            if patch_ready:
                stages.extend(adapter.get("modification_stages", []))
                blockers.append(
                    "Patch execution requires an existing local clone and a reviewed unified diff; this executor does not generate changes, run repository tests, commit, push or open a pull request."
                )
                status = "local_patch_execution_available"
            else:
                blockers.append(
                    "Lumos has no isolated patch executor for this adapter; this is a reviewable modification plan only."
                )
                status = "modification_plan_available"
            stages.extend([
                "delegate_validation_to_repository_native_workflow",
                "publish_source_and_evidence",
            ])
        else:
            blockers.append(
                f"No executable modification adapter is available for this target (adapter status: {adapter_status})."
            )
            stages.append("publish_blocked_plan")
            status = "adapter_unavailable"
        return {
            "plan_version": 4,
            "mode": "modify",
            "status": status,
            "generation_ready": False,
            "source_generation_ready": False,
            "modification_plan_ready": source_ready,
            "execution_ready": False,
            "patch_execution_ready": patch_ready,
            "execution_mode": "local_git_worktree_patch_only" if patch_ready else "blocked",
            "patch_executor": patch_executor,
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
            "adapter_status": adapter_status,
            "ui_strategy": target.get("frontend", "html-css-js"),
            "logic_language": target.get("backend", "python"),
            "planned_stages": stages,
            "blocked_on": blockers,
        }
    blockers: list[str] = []
    stages = ["validate_project_contract", "resolve_stack_and_dependencies"]
    source_generation_ready = bool(adapter and adapter.get("status") == "implemented" and adapter.get("generator"))
    if adapter is None:
        blockers.append("No registered adapter matches this project's platform, stack, domain, frontend and backend. Generation and build are not planned.")
        resolved_adapter = None
        adapter_status = "unsupported"
    else:
        resolved_adapter = adapter["id"]
        adapter_status = adapter["status"]
        if source_generation_ready:
            stages.extend(adapter.get("generation_stages", []))
            stages.extend(adapter.get("verification_stages", []))
        else:
            blockers.append(f"Adapter '{adapter['id']}' is registered as {adapter_status} but has no executable generator/build pipeline.")
    if target["platform"] == "android" and source_generation_ready:
        stages.extend(adapter.get("platform_stages", []))
        blockers.extend(adapter.get("platform_blockers", []))
    elif target["platform"] != "android" and source_generation_ready:
        stages.extend(adapter.get("platform_stages", []))
    stages.append("publish_source_and_evidence")
    return {
        "plan_version": 2,
        "status": "source_generation_available" if source_generation_ready else "adapter_unavailable",
        "generation_ready": False,
        "source_generation_ready": source_generation_ready,
        "project_id": project["project"]["id"],
        "project_name": project["project"]["name"],
        "goal": project["brief"]["user_goal"],
        "target": target,
        "requirements": project["requirements"],
        "acceptance": project["acceptance"],
        "privacy": project["privacy"],
        "requested_stack": requested_stack,
        "resolved_adapter": resolved_adapter,
        "adapter_status": adapter_status,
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