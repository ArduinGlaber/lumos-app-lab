#!/usr/bin/env python3
"""Durable SQLite project registry and append-only activity/evidence store.

This module is a persistence service, not a UI or repository executor.
It stores project state and verifiable evidence without storing credentials.
"""
from __future__ import annotations

from contextlib import contextmanager
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

PROJECT_ID = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
SHA256 = re.compile(r"^[a-fA-F0-9]{64}$")
PROJECT_FIELDS = {
    "name", "repository", "branch", "commit_sha", "contract_version",
    "adapter_id", "status", "current_task", "next_action",
    "approvals", "known_failures",
}
EVIDENCE_KINDS = {"test", "build", "artifact", "device"}
PROJECT_STATUSES = {"planning", "active", "blocked", "paused", "completed", "archived"}
SECRET_FIELD_NAMES = {
    "token", "password", "secret", "authorization", "api_key",
    "apikey", "private_key", "credential", "credentials",
}


class ProjectStoreError(ValueError):
    """Base exception for invalid project-store operations."""


class ProjectConflictError(ProjectStoreError):
    """Raised when a project revision changed since it was read."""


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def _reject_secret_fields(value: Any, location: str = "$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            normalized = str(key).casefold().replace("-", "_")
            if normalized in SECRET_FIELD_NAMES or any(
                marker in normalized for marker in ("token", "password", "secret", "authorization", "api_key", "apikey", "private_key", "credential")
            ):
                raise ProjectStoreError(f"Credential-like field is not allowed at {location}.{key}.")
            _reject_secret_fields(child, f"{location}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_secret_fields(child, f"{location}[{index}]")


class ProjectStore:
    """SQLite-backed project registry with revisions, events and build/test evidence."""

    def __init__(self, database_path: str | Path):
        if str(database_path) == ":memory:":
            raise ProjectStoreError("ProjectStore requires a file-backed database for durable state.")
        self.database_path = Path(database_path)
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._initialize()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(str(self.database_path), timeout=10)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 10000")
        return connection

    @contextmanager
    def _session(self):
        connection = self._connect()
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def _initialize(self) -> None:
        with self._session() as connection:
            connection.execute("PRAGMA journal_mode = WAL")
            connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS projects (
                    project_id TEXT PRIMARY KEY,
                    name TEXT NOT NULL,
                    repository TEXT,
                    branch TEXT,
                    commit_sha TEXT,
                    contract_version INTEGER NOT NULL,
                    adapter_id TEXT,
                    status TEXT NOT NULL,
                    current_task TEXT,
                    next_action TEXT,
                    approvals_json TEXT NOT NULL,
                    known_failures_json TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    revision INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS project_events (
                    event_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
                    event_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    occurred_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS project_evidence (
                    evidence_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    project_id TEXT NOT NULL REFERENCES projects(project_id) ON DELETE CASCADE,
                    kind TEXT NOT NULL CHECK(kind IN ('test','build','artifact','device')),
                    status TEXT NOT NULL,
                    source_commit TEXT,
                    environment TEXT,
                    toolchain_json TEXT NOT NULL,
                    report_uri TEXT,
                    artifact_sha256 TEXT,
                    details_json TEXT NOT NULL,
                    created_at TEXT NOT NULL
                );

                CREATE INDEX IF NOT EXISTS idx_project_events_project_time
                    ON project_events(project_id, occurred_at);
                CREATE INDEX IF NOT EXISTS idx_project_evidence_project_time
                    ON project_evidence(project_id, created_at);
                """
            )

    def create_project(self, record: dict[str, Any]) -> dict[str, Any]:
        if not isinstance(record, dict):
            raise ProjectStoreError("Project record must be an object.")
        _reject_secret_fields(record)
        project_id = record.get("project_id")
        if not isinstance(project_id, str) or not PROJECT_ID.fullmatch(project_id):
            raise ProjectStoreError("project_id must be a lowercase slug of 2–49 characters.")
        unknown = set(record) - PROJECT_FIELDS - {"project_id"}
        if unknown:
            raise ProjectStoreError(f"Unsupported project fields: {', '.join(sorted(unknown))}.")
        name = record.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ProjectStoreError("Project name is required.")
        contract_version = record.get("contract_version", 1)
        if not isinstance(contract_version, int) or contract_version < 1:
            raise ProjectStoreError("contract_version must be a positive integer.")
        commit_sha = record.get("commit_sha")
        if commit_sha is not None and (not isinstance(commit_sha, str) or not re.fullmatch(r"[a-fA-F0-9]{7,64}", commit_sha)):
            raise ProjectStoreError("commit_sha must be a hexadecimal Git commit identifier.")
        status = record.get("status", "planning")
        if not isinstance(status, str) or status not in PROJECT_STATUSES:
            raise ProjectStoreError(f"status must be one of: {', '.join(sorted(PROJECT_STATUSES))}.")
        approvals = record.get("approvals", [])
        failures = record.get("known_failures", [])
        if not isinstance(approvals, list) or not isinstance(failures, list):
            raise ProjectStoreError("approvals and known_failures must be arrays.")
        for field in ("repository", "branch", "adapter_id", "current_task", "next_action"):
            if record.get(field) is not None and not isinstance(record[field], str):
                raise ProjectStoreError(f"{field} must be a string when provided.")
        now = _now()
        values = {
            "project_id": project_id,
            "name": name.strip(),
            "repository": record.get("repository"),
            "branch": record.get("branch"),
            "commit_sha": commit_sha,
            "contract_version": contract_version,
            "adapter_id": record.get("adapter_id"),
            "status": status,
            "current_task": record.get("current_task"),
            "next_action": record.get("next_action"),
            "approvals_json": _json(approvals),
            "known_failures_json": _json(failures),
            "created_at": now,
            "updated_at": now,
            "revision": 1,
        }
        with self._session() as connection:
            try:
                connection.execute(
                    """INSERT INTO projects (
                        project_id,name,repository,branch,commit_sha,contract_version,
                        adapter_id,status,current_task,next_action,approvals_json,
                        known_failures_json,created_at,updated_at,revision
                    ) VALUES (
                        :project_id,:name,:repository,:branch,:commit_sha,:contract_version,
                        :adapter_id,:status,:current_task,:next_action,:approvals_json,
                        :known_failures_json,:created_at,:updated_at,:revision
                    )""",
                    values,
                )
            except sqlite3.IntegrityError as exc:
                raise ProjectStoreError(f"Project already exists or violates registry constraints: {project_id}.") from exc
            self._insert_event(connection, project_id, "project_created", {"status": values["status"]}, now)
        return self.get_project(project_id)

    def update_project(
        self, project_id: str, changes: dict[str, Any], expected_revision: int
    ) -> dict[str, Any]:
        if not isinstance(changes, dict):
            raise ProjectStoreError("Project changes must be an object.")
        _reject_secret_fields(changes)
        if not changes:
            raise ProjectStoreError("At least one project field must be changed.")
        unknown = set(changes) - PROJECT_FIELDS
        if unknown:
            raise ProjectStoreError(f"Unsupported project fields: {', '.join(sorted(unknown))}.")
        if not isinstance(expected_revision, int) or expected_revision < 1:
            raise ProjectStoreError("expected_revision must be a positive integer.")
        if "approvals" in changes and not isinstance(changes["approvals"], list):
            raise ProjectStoreError("approvals must be an array.")
        if "known_failures" in changes and not isinstance(changes["known_failures"], list):
            raise ProjectStoreError("known_failures must be an array.")
        if "contract_version" in changes and (
            not isinstance(changes["contract_version"], int) or changes["contract_version"] < 1
        ):
            raise ProjectStoreError("contract_version must be a positive integer.")
        if "status" in changes and (
            not isinstance(changes["status"], str) or changes["status"] not in PROJECT_STATUSES
        ):
            raise ProjectStoreError(f"status must be one of: {', '.join(sorted(PROJECT_STATUSES))}.")
        if "name" in changes and (
            not isinstance(changes["name"], str) or not changes["name"].strip()
        ):
            raise ProjectStoreError("Project name must be a non-blank string.")
        for field in ("repository", "branch", "adapter_id", "current_task", "next_action"):
            if field in changes and changes[field] is not None and not isinstance(changes[field], str):
                raise ProjectStoreError(f"{field} must be a string when provided.")
        if "commit_sha" in changes and changes["commit_sha"] is not None and (
            not isinstance(changes["commit_sha"], str)
            or not re.fullmatch(r"[a-fA-F0-9]{7,64}", changes["commit_sha"])
        ):
            raise ProjectStoreError("commit_sha must be a hexadecimal Git commit identifier.")

        column_values = {}
        event_values = {}
        for key, value in changes.items():
            column = f"{key}_json" if key in {"approvals", "known_failures"} else key
            column_values[column] = _json(value) if key in {"approvals", "known_failures"} else value
            event_values[key] = value
        column_values["updated_at"] = _now()
        assignments = ", ".join(f"{key} = :{key}" for key in column_values)
        parameters = dict(column_values)
        parameters.update({"project_id": project_id, "expected_revision": expected_revision})
        with self._session() as connection:
            cursor = connection.execute(
                f"""UPDATE projects SET {assignments}, revision = revision + 1
                    WHERE project_id = :project_id AND revision = :expected_revision""",
                parameters,
            )
            if cursor.rowcount != 1:
                exists = connection.execute(
                    "SELECT revision FROM projects WHERE project_id = ?", (project_id,)
                ).fetchone()
                if exists is None:
                    raise ProjectStoreError(f"Unknown project: {project_id}.")
                raise ProjectConflictError(
                    f"Project revision conflict: expected {expected_revision}, current {exists['revision']}."
                )
            self._insert_event(
                connection, project_id, "project_updated",
                {"changed_fields": sorted(changes), "values": event_values},
                column_values["updated_at"],
            )
        return self.get_project(project_id)

    def record_event(self, project_id: str, event_type: str, payload: dict[str, Any]) -> int:
        _reject_secret_fields(payload)
        if not isinstance(event_type, str) or not event_type.strip():
            raise ProjectStoreError("event_type is required.")
        if not isinstance(payload, dict):
            raise ProjectStoreError("Event payload must be an object.")
        with self._session() as connection:
            self._require_project(connection, project_id)
            return self._insert_event(connection, project_id, event_type, payload, _now())

    def record_evidence(self, project_id: str, evidence: dict[str, Any]) -> int:
        if not isinstance(evidence, dict):
            raise ProjectStoreError("Evidence record must be an object.")
        _reject_secret_fields(evidence)
        allowed_fields = {
            "kind", "status", "source_commit", "environment", "toolchain",
            "report_uri", "artifact_sha256", "details",
        }
        unknown = set(evidence) - allowed_fields
        if unknown:
            raise ProjectStoreError(f"Unsupported evidence fields: {', '.join(sorted(unknown))}.")
        kind = evidence.get("kind")
        if not isinstance(kind, str) or kind not in EVIDENCE_KINDS:
            raise ProjectStoreError(f"Evidence kind must be one of: {', '.join(sorted(EVIDENCE_KINDS))}.")
        status = evidence.get("status")
        if not isinstance(status, str) or not status.strip():
            raise ProjectStoreError("Evidence status is required.")
        digest = evidence.get("artifact_sha256")
        if digest is not None and (not isinstance(digest, str) or not SHA256.fullmatch(digest)):
            raise ProjectStoreError("artifact_sha256 must contain exactly 64 hexadecimal characters.")
        source_commit = evidence.get("source_commit")
        if source_commit is not None and (
            not isinstance(source_commit, str) or not re.fullmatch(r"[a-fA-F0-9]{7,64}", source_commit)
        ):
            raise ProjectStoreError("source_commit must be a hexadecimal Git commit identifier.")
        toolchain = evidence.get("toolchain", {})
        details = evidence.get("details", {})
        if not isinstance(toolchain, dict) or not isinstance(details, dict):
            raise ProjectStoreError("toolchain and details must be objects.")
        for field in ("environment", "report_uri"):
            if evidence.get(field) is not None and not isinstance(evidence[field], str):
                raise ProjectStoreError(f"{field} must be a string when provided.")
        created_at = _now()
        with self._session() as connection:
            self._require_project(connection, project_id)
            cursor = connection.execute(
                """INSERT INTO project_evidence (
                    project_id,kind,status,source_commit,environment,toolchain_json,
                    report_uri,artifact_sha256,details_json,created_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?)""",
                (
                    project_id, kind, status, evidence.get("source_commit"),
                    evidence.get("environment"), _json(toolchain), evidence.get("report_uri"),
                    digest.lower() if digest else None, _json(details), created_at,
                ),
            )
            evidence_id = int(cursor.lastrowid)
            self._insert_event(
                connection, project_id, f"{kind}_evidence_recorded",
                {"evidence_id": evidence_id, "status": status, "source_commit": evidence.get("source_commit")},
                created_at,
            )
            return evidence_id

    def get_project(self, project_id: str) -> dict[str, Any]:
        with self._session() as connection:
            row = connection.execute(
                "SELECT * FROM projects WHERE project_id = ?", (project_id,)
            ).fetchone()
        if row is None:
            raise ProjectStoreError(f"Unknown project: {project_id}.")
        result = dict(row)
        result["approvals"] = json.loads(result.pop("approvals_json"))
        result["known_failures"] = json.loads(result.pop("known_failures_json"))
        return result

    def list_projects(self) -> list[dict[str, Any]]:
        with self._session() as connection:
            rows = connection.execute(
                "SELECT project_id FROM projects ORDER BY updated_at DESC, project_id"
            ).fetchall()
        return [self.get_project(row["project_id"]) for row in rows]

    def events_for(self, project_id: str) -> list[dict[str, Any]]:
        with self._session() as connection:
            self._require_project(connection, project_id)
            rows = connection.execute(
                "SELECT event_id,event_type,payload_json,occurred_at FROM project_events "
                "WHERE project_id = ? ORDER BY event_id", (project_id,)
            ).fetchall()
        return [
            {"event_id": row["event_id"], "event_type": row["event_type"],
             "payload": json.loads(row["payload_json"]), "occurred_at": row["occurred_at"]}
            for row in rows
        ]

    def evidence_for(self, project_id: str) -> list[dict[str, Any]]:
        with self._session() as connection:
            self._require_project(connection, project_id)
            rows = connection.execute(
                "SELECT * FROM project_evidence WHERE project_id = ? ORDER BY evidence_id",
                (project_id,),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["toolchain"] = json.loads(item.pop("toolchain_json"))
            item["details"] = json.loads(item.pop("details_json"))
            result.append(item)
        return result

    def resume_project(self, project_id: str) -> dict[str, Any]:
        """Return durable project state plus its event and evidence history."""
        return {
            "project": self.get_project(project_id),
            "events": self.events_for(project_id),
            "evidence": self.evidence_for(project_id),
        }

    @staticmethod
    def _require_project(connection: sqlite3.Connection, project_id: str) -> None:
        row = connection.execute(
            "SELECT 1 FROM projects WHERE project_id = ?", (project_id,)
        ).fetchone()
        if row is None:
            raise ProjectStoreError(f"Unknown project: {project_id}.")

    @staticmethod
    def _insert_event(
        connection: sqlite3.Connection,
        project_id: str,
        event_type: str,
        payload: dict[str, Any],
        occurred_at: str,
    ) -> int:
        cursor = connection.execute(
            "INSERT INTO project_events(project_id,event_type,payload_json,occurred_at) VALUES(?,?,?,?)",
            (project_id, event_type, _json(payload), occurred_at),
        )
        return int(cursor.lastrowid)
