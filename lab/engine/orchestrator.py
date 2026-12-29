"""Factory core orchestrator: gated execution of a work order.

One executor enforces the stage order for every entry point (assistant,
work-order workflow, project creation)::

    validate -> resolve adapter -> approval gate -> generate -> verify
    -> evidence manifest

Rules that used to live only in documents are enforced here:
- a planned or unknown adapter produces an honest blocked result;
- without explicit approval nothing is generated;
- generation, verification and platform build are separate evidence layers;
- every run writes ``evidence-manifest.json`` with stage outcomes, file
  hashes, blockers and the exact next action, so work can resume from
  repository state on a phone with poor connectivity.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

try:
    from .adapter_spi import get_adapter
    from .validate_project import build_plan, load_json, validate_data
except ImportError:  # pragma: no cover - CLI script path
    from adapter_spi import get_adapter  # type: ignore[no-redef]
    from validate_project import build_plan, load_json, validate_data  # type: ignore[no-redef]

SCHEMA = Path(__file__).resolve().parents[1] / "PROJECT_SPEC.schema.json"


def _hash_tree(root: Path) -> dict[str, str]:
    hashes: dict[str, str] = {}
    if not root.exists():
        return hashes
    for path in sorted(root.rglob("*")):
        if path.is_file() and "__pycache__" not in path.parts:
            hashes[str(path.relative_to(root))] = hashlib.sha256(path.read_bytes()).hexdigest()
    return hashes


def _verify_generated(output_dir: Path) -> list[dict[str, Any]]:
    """Static verification layer: compile Python, syntax-check JavaScript."""
    checks: list[dict[str, Any]] = []
    for path in sorted(output_dir.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        try:
            compile(path.read_text(encoding="utf-8"), str(path), "exec")
            checks.append({"check": f"python-compile:{path.relative_to(output_dir)}", "status": "passed"})
        except SyntaxError as exc:
            checks.append({"check": f"python-compile:{path.relative_to(output_dir)}", "status": "failed", "detail": str(exc)})
    node = shutil.which("node")
    for path in sorted(output_dir.rglob("*.js")):
        if node is None:
            checks.append({"check": f"js-syntax:{path.relative_to(output_dir)}", "status": "skipped", "detail": "node not available"})
            continue
        result = subprocess.run([node, "--check", str(path)], capture_output=True, text=True, timeout=30)
        checks.append({
            "check": f"js-syntax:{path.relative_to(output_dir)}",
            "status": "passed" if result.returncode == 0 else "failed",
            **({} if result.returncode == 0 else {"detail": result.stderr.strip()[:500]}),
        })
    return checks


def run_work_order(
    contract_path: Path,
    output_dir: Path,
    *,
    approved: bool = False,
    registry_path: Path | None = None,
) -> dict[str, Any]:
    """Execute one work order through every gate; return the evidence manifest."""
    contract_path = Path(contract_path)
    output_dir = Path(output_dir)
    stages: list[dict[str, Any]] = []
    manifest: dict[str, Any] = {
        "manifest_version": 1,
        "contract": str(contract_path),
        "stages": stages,
        "blockers": [],
    }

    def finish(status: str, next_action: str) -> dict[str, Any]:
        manifest["status"] = status
        manifest["next_action"] = next_action
        manifest["generated_files"] = _hash_tree(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        (output_dir / "evidence-manifest.json").write_text(
            json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        return manifest

    # Gate 1: validate the contract against the schema.
    try:
        project = validate_data(load_json(contract_path), SCHEMA)
    except Exception as exc:  # schema or JSON error: blocked, never repaired silently
        stages.append({"stage": "validate", "status": "failed", "detail": str(exc)[:1000]})
        manifest["blockers"].append(f"Contract validation failed: {exc}")
        return finish("blocked", "Fix the work order JSON and resubmit it.")
    manifest["project_id"] = project["project"]["id"]
    stages.append({"stage": "validate", "status": "passed"})

    # Gate 2: resolve an executable adapter.
    plan = build_plan(project, registry_path)
    manifest["plan"] = plan
    adapter = get_adapter(plan.get("resolved_adapter"), registry_path)
    if adapter is None or not adapter.implemented:
        status = adapter.status if adapter else "unsupported"
        stages.append({"stage": "resolve_adapter", "status": "blocked", "adapter_status": status})
        manifest["blockers"].append(
            f"No executable adapter for this target (adapter status: {status}). "
            "The factory does not improvise unsupported stacks."
        )
        return finish("blocked", "Choose a supported stack or wait for the adapter to be implemented.")
    manifest["adapter_id"] = adapter.id
    manifest["platform_blockers"] = list(adapter.platform_blockers)
    stages.append({"stage": "resolve_adapter", "status": "passed", "adapter_id": adapter.id})

    # Gate 3: explicit approval before generating anything.
    if not approved:
        stages.append({"stage": "approval", "status": "blocked"})
        manifest["blockers"].append("Generation requires explicit approval of the reviewed contract.")
        return finish("awaiting_approval", "Approve the contract, then rerun with approval.")
    stages.append({"stage": "approval", "status": "passed"})

    # Gate 4: generate through the adapter SPI.
    try:
        report = adapter.generate(contract_path, output_dir)  # type: ignore[misc]
    except Exception as exc:
        stages.append({"stage": "generate", "status": "failed", "detail": str(exc)[:1000]})
        manifest["blockers"].append(f"Generation failed: {exc}")
        return finish("failed", "Inspect the generation error; do not claim a generated app.")
    manifest["generation_report"] = report
    stages.append({"stage": "generate", "status": "passed", "report_status": report.get("status")})

    # Gate 5: verify the generated source (separate evidence layer).
    checks = _verify_generated(output_dir)
    manifest["verification"] = checks
    failed = [c for c in checks if c["status"] == "failed"]
    stages.append({"stage": "verify", "status": "failed" if failed else "passed", "checks": len(checks)})
    if failed:
        manifest["blockers"].append("Generated source failed static verification.")
        return finish("failed", "Fix the generator; generated output is not deliverable.")

    return finish(
        "generated",
        "Platform build (APK/emulator in GitHub Actions) is the next evidence layer; "
        "generation alone is not a built or device-tested app.",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("contract", type=Path, help="Work order / project contract JSON.")
    parser.add_argument("--out", type=Path, required=True, help="Output directory for generated source and evidence.")
    parser.add_argument(
        "--approved",
        action="store_true",
        help="The reviewed contract is approved for generation. Owner-submitted work orders count as approval.",
    )
    args = parser.parse_args()
    manifest = run_work_order(args.contract, args.out, approved=args.approved)
    print(json.dumps({"status": manifest["status"], "adapter_id": manifest.get("adapter_id"),
                      "next_action": manifest["next_action"]}, ensure_ascii=False))
    return 0 if manifest["status"] == "generated" else 2


if __name__ == "__main__":
    raise SystemExit(main())
