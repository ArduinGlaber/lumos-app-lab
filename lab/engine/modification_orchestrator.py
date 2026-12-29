"""Gated modification of an existing repository.

Composes inspection, the isolated-worktree patch executor and the GitHub
handoff PR renderer into one executor with enforced gates::

    inspect (clean, exact base) -> approval -> worktree patch
    -> client tests -> evidence manifest + PR body

It never commits, pushes, opens a PR or merges: publication stays a
separate, explicitly approved step. Test commands are explicit argument
lists supplied by the caller (the operator), never shell strings taken
from a contract or patch.
"""
from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from typing import Any

try:
    from .git_patch_executor import execute_patch
    from .github_handoff import pull_request_body
    from .project_inspection import inspect_project
except ImportError:  # pragma: no cover - CLI script path
    from git_patch_executor import execute_patch  # type: ignore[no-redef]
    from github_handoff import pull_request_body  # type: ignore[no-redef]
    from project_inspection import inspect_project  # type: ignore[no-redef]


def run_modification(
    repository: Path,
    *,
    base_ref: str,
    working_branch: str,
    worktree: Path,
    patch: Path,
    purpose: str,
    repository_locator: str,
    approved: bool = False,
    test_command: list[str] | None = None,
    test_timeout: int = 600,
) -> dict[str, Any]:
    stages: list[dict[str, Any]] = []
    manifest: dict[str, Any] = {
        "manifest_version": 1,
        "stages": stages,
        "blockers": [],
        "committed": False,
        "pushed": False,
        "merged": False,
    }

    def finish(status: str, next_action: str) -> dict[str, Any]:
        manifest["status"] = status
        manifest["next_action"] = next_action
        return manifest

    # Gate 1: inspect; base must be a clean, known revision.
    try:
        inspection = inspect_project(repository)
    except Exception as exc:
        stages.append({"stage": "inspect", "status": "failed", "detail": str(exc)[:1000]})
        manifest["blockers"].append(str(exc))
        return finish("blocked", "Provide a readable local clone of the client repository.")
    git = inspection.get("git", {})
    manifest["inspection"] = {
        "file_count": inspection["file_count"],
        "detected_stacks": inspection["detected_stacks"],
        "git": git,
    }
    if not git.get("available") or not git.get("head"):
        stages.append({"stage": "inspect", "status": "blocked"})
        manifest["blockers"].append("Client repository has no known base revision.")
        return finish("blocked", "Clone the repository and identify the exact base commit.")
    if git.get("dirty"):
        stages.append({"stage": "inspect", "status": "blocked"})
        manifest["blockers"].append("Client repository working tree is dirty; refusing to modify over uncommitted work.")
        return finish("blocked", "Commit or stash the client changes, then retry.")
    stages.append({"stage": "inspect", "status": "passed", "head": git["head"]})

    # Gate 2: explicit approval of the reviewed change.
    if not approved:
        stages.append({"stage": "approval", "status": "blocked"})
        manifest["blockers"].append("Modification requires explicit approval of the reviewed patch and purpose.")
        return finish("awaiting_approval", "Approve the change, then rerun with approval.")
    stages.append({"stage": "approval", "status": "passed"})

    # Gate 3: isolated lumos/* worktree + reviewed patch (never commits).
    try:
        applied = execute_patch(Path(repository), base_ref, working_branch, Path(worktree), Path(patch))
    except Exception as exc:
        stages.append({"stage": "patch", "status": "failed", "detail": str(exc)[:1000]})
        manifest["blockers"].append(str(exc))
        return finish("failed", "Fix the patch against the exact base; nothing was committed or pushed.")
    manifest["patch"] = applied
    stages.append({"stage": "patch", "status": "passed", "changed_files": applied["changed_files"]})

    # Gate 4: the client's own tests, in the worktree.
    checks_passed: list[str] = ["patch applies cleanly (git apply --check)", "git diff --check"]
    checks_skipped: list[str] = []
    if test_command:
        try:
            result = subprocess.run(
                test_command, cwd=worktree, capture_output=True, text=True,
                timeout=test_timeout, check=False,
            )
            manifest["tests"] = {
                "command": test_command,
                "returncode": result.returncode,
                "stdout_tail": result.stdout[-2000:],
                "stderr_tail": result.stderr[-2000:],
            }
        except (OSError, subprocess.TimeoutExpired) as exc:
            manifest["tests"] = {"command": test_command, "error": str(exc)}
            stages.append({"stage": "tests", "status": "failed"})
            manifest["blockers"].append(f"Client tests could not complete: {exc}")
            return finish("failed", "Inspect the worktree; the change is not deliverable.")
        if result.returncode != 0:
            stages.append({"stage": "tests", "status": "failed"})
            manifest["blockers"].append("Client test suite failed with the patch applied.")
            return finish("failed", "Fix the patch until the client tests pass; worktree preserved for inspection.")
        stages.append({"stage": "tests", "status": "passed"})
        checks_passed.append(f"client tests: {' '.join(test_command)}")
    else:
        stages.append({"stage": "tests", "status": "skipped"})
        checks_skipped.append("client test suite (no command supplied by the operator)")

    # Evidence: PR body ready for the separate publication step.
    manifest["pull_request_body"] = pull_request_body(
        purpose=purpose,
        repository=repository_locator,
        base_branch=base_ref,
        head_branch=working_branch,
        base_commit=applied["base_commit"],
        checks_passed=checks_passed,
        checks_skipped=checks_skipped,
        known_limitations=[
            "Patch is applied in a local worktree only; not committed, pushed or merged.",
            "Platform/emulator evidence, if any, is a separate layer.",
        ],
    )
    stages.append({"stage": "evidence", "status": "passed"})
    return finish(
        "ready_for_publication",
        "Review the diff and PR body; commit/push/PR require separate explicit approval.",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True)
    parser.add_argument("--base-ref", required=True)
    parser.add_argument("--branch", required=True, help="lumos/<name> working branch")
    parser.add_argument("--worktree", type=Path, required=True)
    parser.add_argument("--patch", type=Path, required=True)
    parser.add_argument("--purpose", required=True)
    parser.add_argument("--repository-locator", required=True, help="owner/repo or GitHub URL for the PR body")
    parser.add_argument("--approved", action="store_true")
    parser.add_argument("--test-command", nargs=argparse.REMAINDER,
                        help="Client test command as explicit arguments, after --test-command")
    parser.add_argument("--manifest-out", type=Path)
    args = parser.parse_args()
    manifest = run_modification(
        args.repository,
        base_ref=args.base_ref,
        working_branch=args.branch,
        worktree=args.worktree,
        patch=args.patch,
        purpose=args.purpose,
        repository_locator=args.repository_locator,
        approved=args.approved,
        test_command=args.test_command or None,
    )
    rendered = json.dumps(manifest, indent=2, ensure_ascii=False) + "\n"
    if args.manifest_out:
        args.manifest_out.parent.mkdir(parents=True, exist_ok=True)
        args.manifest_out.write_text(rendered, encoding="utf-8")
    print(json.dumps({"status": manifest["status"], "next_action": manifest["next_action"]},
                     ensure_ascii=False))
    return 0 if manifest["status"] == "ready_for_publication" else 2


if __name__ == "__main__":
    raise SystemExit(main())
