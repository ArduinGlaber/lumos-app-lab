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
from generate_python_web_starter import generate as generate_python_web_starter  # noqa: E402
from generate_kotlin_compose_starter import generate as generate_kotlin_compose_starter  # noqa: E402

GENERIC_GENERATORS = {
    "python-webview-starter": generate_webview_starter,
    "python-web-starter": generate_python_web_starter,
    "kotlin-compose": generate_kotlin_compose_starter,
}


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
    schema.pop("allOf", None)
    schema["properties"]["brief"]["properties"]["mode"] = {"const": "create"}
    return [{
        "type": "function",
        "function": {
            "name": "create_project_from_spec",
            "description": (
                "Create a new application project only after the user explicitly asks to create it. "
                "Supply a complete Lumos project contract. The current generic source generator supports "
                "Android Python/WebView, native Kotlin/Compose Android, and web Python/HTML/CSS/JS/SQLite projects across application domains; unsupported targets "
                "are recorded as blocked and no source is generated."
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

    Only registered domain-neutral starter generators are executed. Generated
    application code is never run by this operation; only syntax checks are performed.
    """
    contract = validate_data(project_spec, SCHEMA_PATH)
    _reject_embedded_secrets(contract)
    if contract["brief"].get("mode") != "create":
        raise ValueError("The create-project tool accepts only contracts with brief.mode='create'.")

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
    adapter_id = plan.get("resolved_adapter")
    generator = GENERIC_GENERATORS.get(adapter_id)
    if not plan.get("source_generation_ready"):
        return _blocked_project(contract, plan, store)
    if generator is None:
        return _blocked_project(
            contract,
            plan,
            store,
            "The selected adapter is not an approved domain-neutral generator; generic creation will not use product-specific code.",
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
            report = generator(contract_path, output_dir)

        checks = ["project_contract_validation"]
        skipped: list[str] = []
        python_sources = sorted(output_dir.rglob("*.py"))
        if python_sources:
            for source_file in python_sources:
                compile(source_file.read_text(encoding="utf-8"), str(source_file), "exec")
            checks.append("python_source_compilation")
        else:
            skipped.append("python_source_compilation: not applicable to this adapter")
        javascript_file = output_dir / "web" / "app.js"
        node = shutil.which("node")
        node_version = None
        if javascript_file.is_file() and node:
            _run([node, "--check", str(javascript_file)], output_dir)
            node_version = _run([node, "--version"], output_dir)
            checks.append("javascript_syntax")
        elif javascript_file.is_file():
            skipped.append("javascript_syntax: Node.js is not installed on the Lab host")
        else:
            skipped.append("javascript_syntax: not applicable to this adapter")
        if adapter_id == "kotlin-compose":
            skipped.append("android_gradle_build: run by the Kotlin adapter CI, not by chat creation")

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
            "current_task": "Generic application scaffold generated and locally versioned.",
            "next_action": "Implement and verify the project's domain-specific requirements and acceptance criteria.",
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
                "Es un scaffold genérico: todavía faltan los flujos de negocio específicos, "
                "la compilación de APK y cualquier publicación remota."
            ),
            "project_revision": record["revision"],
        }
    except Exception:
        if not registered:
            shutil.rmtree(output_dir, ignore_errors=True)
        raise
