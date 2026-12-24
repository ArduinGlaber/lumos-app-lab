"""Create a project from a validated contract using a trusted registered adapter."""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

ENGINE_ROOT = Path(__file__).resolve().parent
LAB_ROOT = ENGINE_ROOT.parent
REPOSITORY_ROOT = LAB_ROOT.parent
SCHEMA_PATH = LAB_ROOT / "PROJECT_SPEC.schema.json"
if str(ENGINE_ROOT) not in sys.path:
    sys.path.insert(0, str(ENGINE_ROOT))

from project_store import ProjectStore, ProjectStoreError  # noqa: E402
from validate_project import build_plan, load_json, validate_data  # noqa: E402
from generate_webview_starter import generate as generate_webview_starter  # noqa: E402
from generate_data_web import generate as generate_data_web  # noqa: E402


SECRET_PATTERNS = (
    re.compile(r"(?i)\b(?:api[_-]?key|password|secret|access[_-]?token|refresh[_-]?token)\s*[:=]\s*['\"]?[A-Za-z0-9/+=_.-]{16,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{20,}"),
)


def _reject_embedded_secrets(value: Any, location: str = "$") -> None:
    if isinstance(value, dict):
        for key, child in value.items():
            _reject_embedded_secrets(child, f"{location}.{key}")
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _reject_embedded_secrets(child, f"{location}[{index}]")
    elif isinstance(value, str) and any(pattern.search(value) for pattern in SECRET_PATTERNS):
        raise ValueError(
            f"Possible credential detected in project contract at {location}; "
            "use a server-side environment variable or secret reference instead."
        )


def create_project_tool_definition() -> list[dict[str, Any]]:
    """Return the one state-changing project tool exposed to the assistant."""
    schema = load_json(SCHEMA_PATH)
    schema.pop("$schema", None)
    schema.pop("$id", None)
    schema["properties"]["brief"]["properties"]["mode"] = {"const": "create"}
    return [{
        "type": "function",
        "function": {
            "name": "create_project_from_spec",
            "description": (
                "Create a new application project only after the user has reviewed the conversational brief "
                "and explicitly approved creation. Supply a complete Lumos project contract with no unresolved "
                "brief.open_questions. The implemented domain-neutral generator "
                "supports browser-based Python/SQLite web apps with an explicit entity data model. "
                "The Android Python/WebView adapter currently generates a starter scaffold. Unsupported "
                "targets are recorded as blocked and no source is generated."
            ),
            "parameters": {
                "type": "object",
                "properties": {"project_spec": schema},
                "required": ["project_spec"],
                "additionalProperties": False,
            },
        },
    }]


def _run(command: list[str], cwd: Path, timeout: int = 30) -> str:
    env = {
        "PATH": os.environ.get("PATH", ""),
        "HOME": str(Path.home()),
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "GIT_TERMINAL_PROMPT": "0",
    }
    try:
        result = subprocess.run(
            command, cwd=cwd, env=env, capture_output=True, text=True,
            timeout=timeout, check=False,
        )
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"Project setup timed out ({command[0]}).") from None
    if result.returncode:
        detail = (result.stderr or result.stdout or "command failed").strip()
        raise RuntimeError(f"Project setup failed ({command[0]}): {detail[-500:]}")
    return result.stdout.strip()


def _blocked_project(
    contract: dict[str, Any],
    plan: dict[str, Any],
    store: ProjectStore,
    reason: str | None = None,
) -> dict[str, Any]:
    project = contract["project"]
    project_id = project["id"]
    blocker = reason or (
        plan.get("blocked_on") or
        ["No generic source generator is available for the selected platform, domain and stack."]
    )[0]
    adapter_id = plan.get("resolved_adapter")
    store.create_project({
        "project_id": project_id,
        "name": project["name"],
        "contract_version": contract["schema_version"],
        "adapter_id": adapter_id,
        "status": "blocked",
        "current_task": contract["brief"]["user_goal"],
        "next_action": blocker,
        "known_failures": [{"type": "adapter_unavailable", "message": blocker}],
    })
    store.record_event(project_id, "project_creation_blocked", {
        "adapter_id": adapter_id,
        "requested_stack": plan.get("requested_stack"),
        "reason": blocker,
    })
    return {
        "status": "blocked",
        "project_id": project_id,
        "adapter_id": adapter_id,
        "message": (
            f"Registré «{project['name']}» como bloqueado, pero no generé código. "
            f"Motivo: {blocker}"
        ),
    }


def create_project_from_spec(
    project_spec: dict[str, Any],
    database_path: str | Path,
    workspace_root: str | Path | None = None,
) -> dict[str, Any]:
    """Validate, generate, verify and locally version a new project scaffold.

    Only the domain-neutral python-webview-starter generator is executed. Generated
    application code is never run by this operation; only syntax checks are performed.
    """
    contract = validate_data(project_spec, SCHEMA_PATH)
    _reject_embedded_secrets(contract)
    if contract["brief"].get("mode") != "create":
        raise ValueError("The create-project tool accepts only contracts with brief.mode='create'.")

    open_questions = contract["brief"].get("open_questions", [])
    if open_questions:
        questions = "; ".join(str(question) for question in open_questions)
        raise ValueError(
            "Project brief has unresolved questions; resolve them with the user before generation: "
            + questions
        )

    project = contract["project"]
    project_id = project["id"]
    store = ProjectStore(database_path)
    try:
        store.get_project(project_id)
    except ProjectStoreError as error:
        if not str(error).startswith("Unknown project:"):
            raise
    else:
        raise ValueError(f"Project '{project_id}' is already registered.")

    plan = build_plan(contract)
    if not plan.get("source_generation_ready"):
        return _blocked_project(contract, plan, store)
    if plan.get("resolved_adapter") not in {"python-webview-starter", "python-web-crud"}:
        return _blocked_project(
            contract,
            plan,
            store,
            "The selected adapter is product-specific; conversational creation only invokes the domain-neutral python-webview-starter.",
        )

    configured_root = workspace_root or os.environ.get("LUMOS_PROJECTS_DIR")
    root = Path(configured_root).expanduser().resolve() if configured_root else (
        Path.home() / ".local" / "share" / "lumos-app-lab" / "projects"
    ).resolve()
    if root == REPOSITORY_ROOT or REPOSITORY_ROOT in root.parents:
        raise ValueError("Generated projects must be stored outside the Lumos App Lab source repository.")
    root.mkdir(parents=True, exist_ok=True, mode=0o700)

    output_dir = root / project_id
    if output_dir.is_symlink() or output_dir.exists():
        raise ValueError(f"Project output already exists and will not be overwritten: {output_dir}")
    output_dir.mkdir(mode=0o700)
    registered = False
    try:
        with tempfile.TemporaryDirectory(prefix=".lumos-contract-", dir=root) as temporary:
            contract_path = Path(temporary) / "project.json"
            contract_path.write_text(
                json.dumps(contract, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            adapter_id = plan["resolved_adapter"]
            generator = generate_data_web if adapter_id == "python-web-crud" else generate_webview_starter
            report = generator(contract_path, output_dir)

        checks = ["project_contract_validation", "python_source_compilation"]
        skipped: list[str] = []
        node = shutil.which("node")
        node_version = None
        if node:
            _run([node, "--check", str(output_dir / "web" / "app.js")], output_dir)
            node_version = _run([node, "--version"], output_dir)
            checks.append("javascript_syntax")
        else:
            skipped.append("javascript_syntax: Node.js is not installed on the Lab host")

        if not shutil.which("git"):
            raise RuntimeError("Git is required to version the generated project locally.")
        _run(["git", "init", "-b", "main"], output_dir)
        _run(["git", "add", "--all"], output_dir)
        _run([
            "git", "-c", "user.name=Lumos App Lab",
            "-c", "user.email=lumos@local.invalid",
            "commit", "-m", "Initial generated project",
        ], output_dir)
        commit_sha = _run(["git", "rev-parse", "HEAD"], output_dir)

        report_path = output_dir / "generation-report.json"
        report_sha = hashlib.sha256(report_path.read_bytes()).hexdigest()
        record = store.create_project({
            "project_id": project_id,
            "name": project["name"],
            "repository": str(output_dir),
            "branch": "main",
            "commit_sha": commit_sha,
            "contract_version": contract["schema_version"],
            "adapter_id": adapter_id,
            "status": "active",
            "current_task": "Application source generated and locally versioned.",
            "next_action": "Review the generation report and implement any requirements outside the selected adapter capabilities.",
        })
        registered = True
        store.record_event(project_id, "project_source_generated", {
            "adapter_id": adapter_id,
            "workspace_path": str(output_dir),
            "commit_sha": commit_sha,
            "generated_files": report["generated_files"],
            "not_implemented": report["not_implemented"],
        })
        toolchain = {
            "python": sys.version.split()[0],
            "git": _run(["git", "--version"], output_dir),
        }
        if node_version:
            toolchain["node"] = node_version
        store.record_evidence(project_id, {
            "kind": "test",
            "status": "success" if not skipped else "partial",
            "source_commit": commit_sha,
            "environment": "local",
            "toolchain": toolchain,
            "details": {"checks": checks, "skipped": skipped},
        })
        store.record_evidence(project_id, {
            "kind": "artifact",
            "status": "generated",
            "source_commit": commit_sha,
            "environment": "local",
            "report_uri": str(report_path),
            "artifact_sha256": report_sha,
            "details": {"artifact": "generation-report.json"},
        })
        verification = ", ".join(checks)
        if skipped:
            verification += "; omitido: " + ", ".join(skipped)
        return {
            "status": "created",
            "project_id": project_id,
            "name": project["name"],
            "adapter_id": adapter_id,
            "workspace_path": str(output_dir),
            "branch": "main",
            "commit_sha": commit_sha,
            "report_sha256": report_sha,
            "checks": checks,
            "skipped_checks": skipped,
            "message": (
                f"Creé y registré «{project['name']}» en {output_dir}. "
                f"El código está en la rama local main, commit {commit_sha[:12]}. "
                f"Comprobaciones: {verification}. "
                "La generación cubre las capacidades declaradas en el informe; quedan fuera de alcance: "
                "las capacidades pendientes del generation-report.json y la publicación remota."
            ),
            "project_revision": record["revision"],
        }
    except Exception:
        if not registered:
            shutil.rmtree(output_dir, ignore_errors=True)
        raise
