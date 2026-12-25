"""Versioned project changes, impact-aware task gating and resumable state.

Change decisions are workflow records supplied by the conversational operator;
they are not proof of user identity or cryptographic authorization.
"""
from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from project_store import ProjectStore

_CHANGE_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,63}$")
_TASK_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:-]{0,127}$")
_CHANGE_DECISIONS = {"approved", "rejected", "changes_requested"}


class ProjectChangeError(ValueError):
    """Raised when a project change or revision transition is invalid."""


class StaleWorkContextError(ProjectChangeError):
    """Raised when a task is based on a superseded requirement or plan."""


def _snapshot(value: Any, label: str) -> tuple[dict[str, Any], str]:
    if not isinstance(value, dict):
        raise ProjectChangeError(f"{label} must be an object.")
    try:
        encoded = json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    except (TypeError, ValueError) as exc:
        raise ProjectChangeError(f"{label} must contain JSON-compatible values.") from exc
    return value, hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _events(store: ProjectStore, project_id: str) -> list[dict[str, Any]]:
    return store.events_for(project_id)


def _active_revision(events: list[dict[str, Any]]) -> dict[str, Any] | None:
    active = [
        event for event in events
        if event["event_type"] in {"project_revisions_initialized", "project_revisions_activated"}
    ]
    return active[-1] if active else None


def _latest_change_events(events: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for event in events:
        if event["event_type"] not in {
            "project_change_requested", "project_change_revised", "project_change_resolved"
        }:
            continue
        change_id = event["payload"].get("change_id")
        if isinstance(change_id, str):
            latest[change_id] = event
    return latest


def _pending_change(events: list[dict[str, Any]]) -> tuple[str, dict[str, Any]] | None:
    pending = [
        (change_id, event) for change_id, event in _latest_change_events(events).items()
        if event["event_type"] in {"project_change_requested", "project_change_revised"}
    ]
    if len(pending) > 1:
        raise ProjectChangeError("Project history contains more than one pending change.")
    return pending[0] if pending else None


def _change_payload(
    change_id: str,
    summary: str,
    specification: dict[str, Any],
    plan: dict[str, Any],
    impact: dict[str, Any],
    base: dict[str, Any],
) -> dict[str, Any]:
    if not isinstance(impact, dict):
        raise ProjectChangeError("impact must be an object.")
    spec, spec_hash = _snapshot(specification, "Updated specification")
    implementation_plan, plan_hash = _snapshot(plan, "Updated implementation plan")
    affected_tasks = impact.get("affected_tasks")
    if not isinstance(affected_tasks, list) or not affected_tasks:
        raise ProjectChangeError("impact.affected_tasks must identify affected task IDs or contain '*'.")
    if any(item != "*" and (not isinstance(item, str) or not _TASK_ID.fullmatch(item)) for item in affected_tasks):
        raise ProjectChangeError("impact.affected_tasks contains an invalid task ID.")
    if any(not isinstance(item, str) or not item.strip() for item in affected_tasks):
        raise ProjectChangeError("Every affected task ID must be a non-empty string.")
    if "*" in affected_tasks and len(affected_tasks) != 1:
        raise ProjectChangeError("Use '*' alone when the change affects all tasks.")
    for field in ("affected_requirements", "affected_acceptance_criteria"):
        values = impact.get(field, [])
        if not isinstance(values, list) or any(not isinstance(item, str) or not item.strip() for item in values):
            raise ProjectChangeError(f"impact.{field} must be an array of non-empty strings.")
    impact_summary = impact.get("summary", "")
    if not isinstance(impact_summary, str):
        raise ProjectChangeError("impact.summary must be a string.")
    return {
        "change_id": change_id,
        "summary": summary.strip(),
        "base_specification_revision": base["specification_revision"],
        "base_plan_revision": base["plan_revision"],
        "proposed_specification_revision": base["specification_revision"] + 1,
        "proposed_plan_revision": base["plan_revision"] + 1,
        "specification": spec,
        "specification_sha256": spec_hash,
        "implementation_plan": implementation_plan,
        "plan_sha256": plan_hash,
        "impact": {
            "summary": impact_summary.strip(),
            "affected_requirements": impact.get("affected_requirements", []),
            "affected_acceptance_criteria": impact.get("affected_acceptance_criteria", []),
            "affected_tasks": affected_tasks,
        },
    }


def initialize_project_revisions(
    store: ProjectStore,
    project_id: str,
    specification: dict[str, Any],
    implementation_plan: dict[str, Any],
) -> dict[str, Any]:
    """Persist the initial reviewed specification and plan as revision 1."""
    events = _events(store, project_id)
    if _active_revision(events) is not None:
        raise ProjectChangeError("Project revisions have already been initialized.")
    spec, spec_hash = _snapshot(specification, "Specification")
    plan, plan_hash = _snapshot(implementation_plan, "Implementation plan")
    event_id = store.record_event(project_id, "project_revisions_initialized", {
        "specification_revision": 1,
        "plan_revision": 1,
        "specification": spec,
        "specification_sha256": spec_hash,
        "implementation_plan": plan,
        "plan_sha256": plan_hash,
    })
    return {"event_id": event_id, "specification_revision": 1, "plan_revision": 1,
            "specification_sha256": spec_hash, "plan_sha256": plan_hash}


def request_project_change(
    store: ProjectStore,
    project_id: str,
    change_id: str,
    summary: str,
    updated_specification: dict[str, Any],
    updated_plan: dict[str, Any],
    impact: dict[str, Any],
) -> int:
    """Record a proposed correction without activating it before approval."""
    if not isinstance(change_id, str) or not _CHANGE_ID.fullmatch(change_id):
        raise ProjectChangeError("change_id must be a lowercase slug of 2–64 characters.")
    if not isinstance(summary, str) or not summary.strip():
        raise ProjectChangeError("Change summary is required.")
    events = _events(store, project_id)
    active = _active_revision(events)
    if active is None:
        raise ProjectChangeError("Initialize project revisions before requesting changes.")
    if _pending_change(events) is not None:
        raise ProjectChangeError("A project change is already awaiting a decision.")
    if change_id in _latest_change_events(events):
        raise ProjectChangeError("change_id already exists; use revise_project_change when changes were requested.")
    payload = _change_payload(change_id, summary, updated_specification, updated_plan, impact, active["payload"])
    return store.record_event(project_id, "project_change_requested", payload)


def revise_project_change(
    store: ProjectStore,
    project_id: str,
    change_id: str,
    summary: str,
    updated_specification: dict[str, Any],
    updated_plan: dict[str, Any],
    impact: dict[str, Any],
) -> int:
    """Submit a revised proposal after the prior proposal received changes_requested."""
    events = _events(store, project_id)
    latest = _latest_change_events(events).get(change_id)
    active = _active_revision(events)
    if active is None or latest is None or latest["event_type"] != "project_change_resolved":
        raise ProjectChangeError("Only a change with a recorded changes_requested decision can be revised.")
    if not isinstance(change_id, str) or not _CHANGE_ID.fullmatch(change_id):
        raise ProjectChangeError("change_id must be a lowercase slug of 2–64 characters.")
    if latest["payload"].get("decision") != "changes_requested":
        raise ProjectChangeError("The previous decision did not request changes.")
    if _pending_change(events) is not None:
        raise ProjectChangeError("A project change is already awaiting a decision.")
    if not isinstance(summary, str) or not summary.strip():
        raise ProjectChangeError("Change summary is required.")
    payload = _change_payload(change_id, summary, updated_specification, updated_plan, impact, active["payload"])
    return store.record_event(project_id, "project_change_revised", payload)


def resolve_project_change(
    store: ProjectStore,
    project_id: str,
    change_id: str,
    decision: str,
    note: str = "",
) -> int:
    """Resolve the pending change; activate new revisions only on approval."""
    if not isinstance(decision, str) or decision not in _CHANGE_DECISIONS:
        raise ProjectChangeError("decision must be one of: approved, rejected, changes_requested.")
    if not isinstance(note, str):
        raise ProjectChangeError("Decision note must be a string.")
    events = _events(store, project_id)
    pending = _pending_change(events)
    if pending is None or pending[0] != change_id:
        raise ProjectChangeError("The specified change is not awaiting a decision.")
    proposal = pending[1]["payload"]
    resolution_id = store.record_event(project_id, "project_change_resolved", {
        "change_id": change_id, "decision": decision, "note": note.strip(),
    })
    if decision == "approved":
        store.record_event(project_id, "project_revisions_activated", {
            "change_id": change_id,
            "specification_revision": proposal["proposed_specification_revision"],
            "plan_revision": proposal["proposed_plan_revision"],
            "specification": proposal["specification"],
            "specification_sha256": proposal["specification_sha256"],
            "implementation_plan": proposal["implementation_plan"],
            "plan_sha256": proposal["plan_sha256"],
            "affected_tasks": proposal["impact"]["affected_tasks"],
        })
    return resolution_id


def begin_project_task(store: ProjectStore, project_id: str, task_id: str) -> dict[str, Any]:
    """Capture the active revision pair for a task before work begins."""
    if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
        raise ProjectChangeError("task_id is invalid.")
    events = _events(store, project_id)
    if _pending_change(events) is not None:
        raise ProjectChangeError("Do not start work while a project change awaits a decision.")
    active = _active_revision(events)
    if active is None:
        raise ProjectChangeError("Initialize project revisions before starting tasks.")
    payload = active["payload"]
    context = {
        "project_id": project_id,
        "task_id": task_id,
        "specification_revision": payload["specification_revision"],
        "plan_revision": payload["plan_revision"],
        "specification_sha256": payload["specification_sha256"],
        "plan_sha256": payload["plan_sha256"],
    }
    store.record_event(project_id, "project_task_started", context)
    return context


def require_current_task_context(
    store: ProjectStore, project_id: str, context: dict[str, Any]
) -> None:
    """Reject work superseded by a later approved change affecting its task."""
    if not isinstance(context, dict) or context.get("project_id") != project_id:
        raise ProjectChangeError("Task context does not belong to this project.")
    task_id = context.get("task_id")
    if not isinstance(task_id, str) or not _TASK_ID.fullmatch(task_id):
        raise ProjectChangeError("Task context has an invalid task_id.")
    for field in ("specification_revision", "plan_revision"):
        value = context.get(field)
        if not isinstance(value, int) or value < 1:
            raise ProjectChangeError(f"Task context has an invalid {field}.")
    events = _events(store, project_id)
    if _pending_change(events) is not None:
        raise StaleWorkContextError("A project change awaits a decision; pause this work.")
    for event in events:
        if event["event_type"] != "project_revisions_activated":
            continue
        payload = event["payload"]
        if (
            payload["specification_revision"] > context.get("specification_revision", 0)
            or payload["plan_revision"] > context.get("plan_revision", 0)
        ):
            affected = payload.get("affected_tasks", ["*"])
            if "*" in affected or task_id in affected:
                raise StaleWorkContextError(
                    f"Task '{task_id}' is stale after approved change '{payload.get('change_id')}'."
                )


def complete_project_task(
    store: ProjectStore, project_id: str, context: dict[str, Any], result: dict[str, Any] | None = None
) -> int:
    """Record completion only when the task's captured requirements remain current."""
    require_current_task_context(store, project_id, context)
    if result is not None and not isinstance(result, dict):
        raise ProjectChangeError("Task result must be an object.")
    return store.record_event(project_id, "project_task_completed", {
        **context, "result": result or {},
    })


def resume_project_work(store: ProjectStore, project_id: str) -> dict[str, Any]:
    """Reconstruct active revisions, pending change, task status and existing evidence."""
    state = store.resume_project(project_id)
    events = state["events"]
    active = _active_revision(events)
    latest_changes = _latest_change_events(events)
    pending = [
        {"change_id": key, "proposal": event["payload"]}
        for key, event in latest_changes.items()
        if event["event_type"] in {"project_change_requested", "project_change_revised"}
    ]
    task_events: dict[str, dict[str, Any]] = {}
    for event in events:
        if event["event_type"] not in {"project_task_started", "project_task_completed"}:
            continue
        task_id = event["payload"].get("task_id")
        if isinstance(task_id, str):
            task_events[task_id] = event
    task_states: dict[str, dict[str, Any]] = {}
    for task_id, event in task_events.items():
        completed = event["event_type"] == "project_task_completed"
        status = "completed" if completed else "in_progress"
        if not completed or not pending:
            try:
                require_current_task_context(store, project_id, event["payload"])
            except StaleWorkContextError as exc:
                status = "paused_pending_change" if "awaits a decision" in str(exc) else (
                    "review_required" if completed else "stale"
                )
        task_states[task_id] = {
            "status": status,
            "last_event_id": event["event_id"],
            "context": event["payload"],
        }
    return {
        **state,
        "active_revisions": active["payload"] if active else None,
        "pending_changes": pending,
        "tasks": task_states,
    }
