#!/usr/bin/env python3
"""Apply a reviewed unified diff in an isolated local Git worktree; never commit or push."""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
from pathlib import Path
from typing import Any

MAX_PATCH_BYTES = 8_000_000
BRANCH_PATTERN = re.compile(r"^lumos/[a-z0-9][a-z0-9-]{1,48}$")


def _git(repository: Path, *args: str, timeout: int = 30, check: bool = True) -> str:
    try:
        result = subprocess.run(
            ["git", *args],
            cwd=repository,
            capture_output=True,
            text=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ValueError(f"Git command could not complete: {exc}") from exc
    if check and result.returncode:
        detail = (result.stderr or result.stdout).strip()
        raise ValueError(f"git {' '.join(args)} failed: {detail}")
    return result.stdout


def _repository_root(path: Path) -> Path:
    path = Path(path).resolve()
    if not path.exists() or not path.is_dir():
        raise ValueError(f"Repository path is not a directory: {path}")
    root = _git(path, "rev-parse", "--show-toplevel").strip()
    return Path(root).resolve()


def prepare_worktree(
    repository_path: Path,
    base_ref: str,
    working_branch: str,
    worktree_path: Path,
) -> dict[str, str]:
    """Create a new lumos/* branch in a separate worktree from an existing local clone."""
    repository = _repository_root(repository_path)
    if not isinstance(base_ref, str) or not base_ref or base_ref.startswith("-"):
        raise ValueError("A valid base ref is required.")
    if not BRANCH_PATTERN.fullmatch(working_branch):
        raise ValueError("Working branch must match lumos/<lowercase-name>.")
    _git(repository, "check-ref-format", "--branch", working_branch)
    _git(repository, "check-ref-format", "--allow-onelevel", base_ref)
    base_commit = _git(repository, "rev-parse", "--verify", f"{base_ref}^{{commit}}").strip()

    worktree = Path(worktree_path).resolve()
    if worktree == repository or repository in worktree.parents:
        raise ValueError("Worktree destination must be outside the source repository.")
    if worktree.exists():
        raise ValueError(f"Worktree destination already exists: {worktree}")
    branch_exists = _git(repository, "branch", "--list", working_branch).strip()
    if branch_exists:
        raise ValueError(f"Working branch already exists: {working_branch}")

    worktree.parent.mkdir(parents=True, exist_ok=True)
    _git(repository, "worktree", "add", "-b", working_branch, str(worktree), base_commit, timeout=60)
    return {
        "repository": str(repository),
        "base_ref": base_ref,
        "base_commit": base_commit,
        "working_branch": working_branch,
        "worktree": str(worktree),
    }


def apply_reviewed_patch(worktree_path: Path, patch_path: Path) -> dict[str, Any]:
    """Check and apply a unified diff without staging, committing or pushing it."""
    worktree = _repository_root(Path(worktree_path))
    branch = _git(worktree, "branch", "--show-current").strip()
    if not BRANCH_PATTERN.fullmatch(branch):
        raise ValueError("Patch application is restricted to a lumos/* working branch.")
    status = _git(worktree, "status", "--porcelain").strip()
    if status:
        raise ValueError("Worktree must be clean before applying a reviewed patch.")

    patch = Path(patch_path).resolve()
    if not patch.is_file():
        raise ValueError(f"Patch file does not exist: {patch}")
    patch_bytes = patch.read_bytes()
    if not patch_bytes or len(patch_bytes) > MAX_PATCH_BYTES:
        raise ValueError("Patch must be between 1 byte and 8 MB.")
    if b"diff --git " not in patch_bytes:
        raise ValueError("Only a Git unified diff is accepted.")
    digest = hashlib.sha256(patch_bytes).hexdigest()

    _git(worktree, "apply", "--check", str(patch), timeout=30)
    _git(worktree, "apply", str(patch), timeout=30)
    _git(worktree, "diff", "--check")
    changed_files = [
        item for item in _git(worktree, "diff", "--name-only").splitlines() if item
    ]
    if not changed_files:
        raise ValueError("Patch applied no file changes.")
    diff_stat = _git(worktree, "diff", "--stat").strip()
    return {
        "status": "patch_applied_uncommitted",
        "working_branch": branch,
        "worktree": str(worktree),
        "patch_sha256": digest,
        "changed_files": changed_files,
        "diff_stat": diff_stat,
        "committed": False,
        "pushed": False,
        "tests_executed": False,
    }


def execute_patch(
    repository_path: Path,
    base_ref: str,
    working_branch: str,
    worktree_path: Path,
    patch_path: Path,
) -> dict[str, Any]:
    prepared = prepare_worktree(repository_path, base_ref, working_branch, worktree_path)
    try:
        applied = apply_reviewed_patch(worktree_path, patch_path)
    except Exception:
        # A failed patch must not strand an empty/partially modified worktree
        # or reserve the requested branch name for a later retry.
        repository = Path(prepared["repository"])
        worktree = Path(prepared["worktree"])
        _git(repository, "worktree", "remove", "--force", str(worktree), check=False)
        _git(repository, "branch", "-D", working_branch, check=False)
        raise
    return {**prepared, **applied}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repository", type=Path, required=True, help="Existing local Git clone.")
    parser.add_argument("--base-ref", required=True, help="Existing local branch, tag or commit.")
    parser.add_argument("--branch", required=True, help="New branch name, required prefix lumos/.")
    parser.add_argument("--worktree", type=Path, required=True, help="New isolated worktree destination.")
    parser.add_argument("--patch", type=Path, required=True, help="Reviewed Git unified diff.")
    parser.add_argument("--report-out", type=Path, help="Optional JSON report destination.")
    args = parser.parse_args()
    try:
        report = execute_patch(
            args.repository, args.base_ref, args.branch, args.worktree, args.patch
        )
        rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.report_out:
            args.report_out.parent.mkdir(parents=True, exist_ok=True)
            args.report_out.write_text(rendered, encoding="utf-8")
        print(rendered, end="")
        return 0
    except ValueError as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
