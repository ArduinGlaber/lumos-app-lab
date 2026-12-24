"""Conversational staged-approval checkpoints backed by the project event log.

This records workflow decisions supplied by the ChatGPT conversation. It does
not authenticate the speaker or prove that a recorded decision came directly
from the human user; it is an auditable coordination mechanism, not an
authorization/security boundary.
"""
from __future__ import annotations

from typing import Any

from project_store import ProjectStore

CHECKPOINTS = (
    "brief_review",
    "implementation_plan",
    "implementation",
    "verification",
    "delivery",
)
DECISIONS = {"approved", "rejected", "changes_requested"}


class ApprovalFlowError(ValueError):
    """Raised when a staged-approval transition is invalid."""


class ApprovalRequiredError(ApprovalFlowError):
    """Raised when a required checkpoint has not been approved."""


def _checkpoint_history(store: ProjectStore, project_id: str) -> list[dict[str, Any]]:
    return [
        event for event in store.events_for(project_id)
        if event["event_type"].startswith("approval_checkpoint_")
    ]


def _latest_by_checkpoint(history: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    latest: dict[str, dict[str, Any]] = {}
    for event in history:
        checkpoint_id = event["payload"].get("checkpoint_id")
        if isinstance(checkpoint_id, str):
            latest[checkpoint_id] = event
    return latest


def request_checkpoint(
    store: ProjectStore,
    project_id: str,
    checkpoint_id: str,
    summary: str,
) -> int:
    """Record a checkpoint request, enforcing order and one pending decision."""
    if checkpoint_id not in CHECKPOINTS:
        raise ApprovalFlowError(f"Unknown checkpoint: {checkpoint_id}.")
    if not isinstance(summary, str) or not summary.strip():
        raise ApprovalFlowError("Checkpoint summary is required.")

    latest = _latest_by_checkpoint(_checkpoint_history(store, project_id))
    pending = [
        key for key, event in latest.items()
        if event["event_type"] == "approval_checkpoint_requested"
    ]
    if pending:
        raise ApprovalFlowError(
            "A checkpoint is already awaiting a decision: " + ", ".join(sorted(pending)) + "."
        )

    completed = {
        key for key, event in latest.items()
        if event["event_type"] == "approval_checkpoint_resolved"
        and event["payload"].get("decision") == "approved"
    }
    expected = next((item for item in CHECKPOINTS if item not in completed), None)
    if expected is None:
        raise ApprovalFlowError("All staged-approval checkpoints are already approved.")
    if checkpoint_id != expected:
        raise ApprovalFlowError(f"Checkpoint '{checkpoint_id}' is out of order; expected '{expected}'.")

    return store.record_event(project_id, "approval_checkpoint_requested", {
        "checkpoint_id": checkpoint_id,
        "summary": summary.strip(),
    })


def resolve_checkpoint(
    store: ProjectStore,
    project_id: str,
    checkpoint_id: str,
    decision: str,
    note: str = "",
) -> int:
    """Record the conversational decision for the currently pending checkpoint."""
    if checkpoint_id not in CHECKPOINTS:
        raise ApprovalFlowError(f"Unknown checkpoint: {checkpoint_id}.")
    if decision not in DECISIONS:
        raise ApprovalFlowError(
            "decision must be one of: " + ", ".join(sorted(DECISIONS)) + "."
        )
    if not isinstance(note, str):
        raise ApprovalFlowError("Decision note must be a string.")

    latest = _latest_by_checkpoint(_checkpoint_history(store, project_id))
    pending = [
        key for key, event in latest.items()
        if event["event_type"] == "approval_checkpoint_requested"
    ]
    if pending != [checkpoint_id]:
        raise ApprovalFlowError("The specified checkpoint is not the pending checkpoint.")

    return store.record_event(project_id, "approval_checkpoint_resolved", {
        "checkpoint_id": checkpoint_id,
        "decision": decision,
        "note": note.strip(),
    })


def require_checkpoint_approval(
    store: ProjectStore, project_id: str, checkpoint_id: str
) -> None:
    """Raise unless the latest recorded decision for this checkpoint is approved."""
    if checkpoint_id not in CHECKPOINTS:
        raise ApprovalFlowError(f"Unknown checkpoint: {checkpoint_id}.")
    latest = _latest_by_checkpoint(_checkpoint_history(store, project_id)).get(checkpoint_id)
    if (
        latest is None
        or latest["event_type"] != "approval_checkpoint_resolved"
        or latest["payload"].get("decision") != "approved"
    ):
        raise ApprovalRequiredError(
            f"Checkpoint '{checkpoint_id}' has not been approved; do not proceed."
        )
