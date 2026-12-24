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
                "Create a new application project only after the user explicitly asks to create it. "
                "Supply a complete Lumos project contract. The implemented domain-neutral generator "
                "supports browser-based Python/SQLite CRUD apps with an explicit entity data model. "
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




def _smoke_test_generated_web(output_dir: Path) -> None:
    """Exercise a generated CRUD app over HTTP using an isolated temporary SQLite DB."""
    import importlib.util
    from threading import Thread
    from urllib.parse import quote
    from urllib.request import Request, urlopen

    server_path = output_dir / "server.py"
    spec = importlib.util.spec_from_file_location("lumos_generated_web_smoke", server_path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load the generated web application server.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    entities = module.MODEL.get("entities", [])
    if not entities:
        raise RuntimeError("Generated application has no entities to smoke-test.")
    entity = entities[0]
    fields = entity.get("fields", [])
    values: dict[str, Any] = {}
    for field in fields:
        if not field.get("required"):
            continue
        kind = field["type"]
        if kind in {"text", "long_text"}:
            values[field["id"]] = "Lumos smoke record"
        elif kind == "email":
            values[field["id"]] = "smoke@example.test"
        elif kind == "date":
            values[field["id"]] = "2026-01-01"
        elif kind == "integer":
            values[field["id"]] = 7
        elif kind == "number":
            values[field["id"]] = 1.5
        elif kind == "boolean":
            values[field["id"]] = True
    if not values:
        raise RuntimeError("Generated entity has no required fields for a meaningful CRUD smoke test.")

    searchable = next(
        (field for field in fields
         if field.get("searchable", True) and field["type"] in {"text", "long_text"}),
        None,
    )
    mutable = next(
        (field for field in fields if field["id"] in values),
        None,
    )
    if mutable is None:
        raise RuntimeError("Generated entity has no field that can be updated in the smoke test.")

    with tempfile.TemporaryDirectory(prefix="lumos-generated-app-smoke-") as temporary:
        module.DB_PATH = Path(temporary) / "smoke.sqlite3"
        server = module.ThreadingHTTPServer(("127.0.0.1", 0), module.Handler)
        thread = Thread(target=server.serve_forever, daemon=True)
        thread.start()
        base = f"http://127.0.0.1:{server.server_port}"

        def call(path: str, method: str = "GET", payload: dict[str, Any] | None = None):
            data = None if payload is None else json.dumps(payload).encode("utf-8")
            request = Request(
                base + path,
                data=data,
                headers={"Content-Type": "application/json"},
                method=method,
            )
            with urlopen(request, timeout=5) as response:
                body = response.read()
                content_type = response.headers.get("Content-Type", "")
                value = json.loads(body) if "application/json" in content_type else body.decode("utf-8")
                return response.status, value

        try:
            status, html_body = call("/")
            if status != 200 or b"<main" not in html_body.encode("utf-8"):
                raise RuntimeError("Generated application did not serve its HTML interface.")
            status, model_body = call("/project-model.json")
            if status != 200 or model_body.get("data_model", {}).get("entities", [])[0]["id"] != entity["id"]:
                raise RuntimeError("Generated application did not serve its project model.")
            status, js_body = call("/app.js")
            if status != 200 or "addEventListener" not in js_body:
                raise RuntimeError("Generated application did not serve its interactive JavaScript.")

            status, created = call("/api/" + entity["id"], "POST", values)
            if status != 201 or not created or not created.get("item", {}).get("id"):
                raise RuntimeError("Generated application failed to create a record.")
            record_id = created["item"]["id"]

            query = quote(str(values[searchable["id"]])) if searchable else ""
            suffix = "?q=" + query if searchable else ""
            status, listing = call("/api/" + entity["id"] + suffix)
            if status != 200 or not any(item["id"] == record_id for item in listing.get("items", [])):
                raise RuntimeError("Generated application failed to list/search the created record.")

            field_id = mutable["id"]
            old_value = values[field_id]
            if isinstance(old_value, str):
                new_value = old_value + " updated"
            elif isinstance(old_value, bool):
                new_value = not old_value
            elif isinstance(old_value, int):
                new_value = old_value + 1
            else:
                new_value = old_value + 1.0
            status, updated = call(
                f"/api/{entity['id']}/{record_id}", "PUT", {field_id: new_value}
            )
            if status != 200 or updated.get("item", {}).get(field_id) != new_value:
                raise RuntimeError("Generated application failed to update a record.")

            status, deleted = call(f"/api/{entity['id']}/{record_id}", "DELETE", {})
            if status != 200 or not deleted.get("deleted"):
                raise RuntimeError("Generated application failed to delete a record.")
            status, listing = call("/api/" + entity["id"])
            if status != 200 or any(item["id"] == record_id for item in listing.get("items", [])):
                raise RuntimeError("Deleted record remained in the generated application.")
        finally:
            server.shutdown()
            server.server_close()
            thread.join(timeout=5)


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
    """Validate, generate, smoke-test supported web CRUD apps and locally version them."""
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

        if adapter_id == "python-web-crud":
            _smoke_test_generated_web(output_dir)
            checks.append("generated_application_http_crud_smoke")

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


def main(argv: list[str] | None = None) -> int:
    """Create a project locally from a validated JSON project contract."""
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project_spec", type=Path, help="Path to a Lumos project contract JSON file.")
    parser.add_argument(
        "--database",
        type=Path,
        default=Path(os.environ.get(
            "LUMOS_PROJECT_DB",
            str(Path.home() / ".local" / "share" / "lumos-app-lab" / "projects.sqlite3"),
        )),
        help="Project registry SQLite database path.",
    )
    parser.add_argument(
        "--workspace",
        type=Path,
        default=Path(os.environ["LUMOS_PROJECTS_DIR"]) if os.environ.get("LUMOS_PROJECTS_DIR") else None,
        help="Directory where generated client projects are stored.",
    )
    args = parser.parse_args(argv)
    try:
        contract = load_json(args.project_spec)
        result = create_project_from_spec(contract, args.database, args.workspace)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0 if result.get("status") == "created" else 2
    except (ValueError, RuntimeError, OSError) as error:
        print(json.dumps({"status": "error", "message": str(error)}, ensure_ascii=False, indent=2), file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
