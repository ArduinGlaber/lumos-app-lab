"""Pure preflight and publication-manifest helpers for ChatGPT-operated GitHub handoffs.

This module deliberately performs no network calls and stores no GitHub credentials.
ChatGPT performs remote reads/writes with its authorized GitHub connection; successful
local planning is never reported as remote publication or validation.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import urlparse

OWNER_RE = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})$")
REPO_RE = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
SHA_RE = re.compile(r"^[0-9a-fA-F]{40}$")
PROJECT_RE = re.compile(r"^[a-z0-9][a-z0-9-]{1,48}$")
SECRET_PATTERNS = (
    re.compile(r"(?i)\b(?:api[_-]?key|password|secret|access[_-]?token|refresh[_-]?token)\s*[:=]\s*['\"]?[A-Za-z0-9/+=_.-]{16,}"),
    re.compile(r"\bsk-[A-Za-z0-9_-]{20,}\b"),
    re.compile(r"\bgh[pousr]_[A-Za-z0-9_]{20,}\b"),
    re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._~+/-]{20,}"),
)


class GitHubHandoffError(ValueError):
    """Raised when a repository handoff cannot safely proceed."""


def normalize_repository_locator(value: str) -> str:
    """Return owner/repo from a GitHub URL or owner/repo locator."""
    if not isinstance(value, str) or not value.strip():
        raise GitHubHandoffError("A GitHub repository URL or owner/repo locator is required.")
    raw = value.strip()
    if "://" not in raw:
        if raw.count("/") != 1:
            raise GitHubHandoffError("Repository locator must be exactly owner/repo.")
        owner, repo = raw.split("/", 1)
    else:
        parsed = urlparse(raw)
        if parsed.scheme != "https" or parsed.netloc.lower() != "github.com":
            raise GitHubHandoffError("Only canonical https://github.com/owner/repo URLs are accepted.")
        if parsed.query or parsed.fragment:
            raise GitHubHandoffError("Repository URL must not contain query parameters or fragments.")
        parts = [part for part in parsed.path.split("/") if part]
        if len(parts) != 2:
            raise GitHubHandoffError("Repository URL must identify exactly one repository.")
        owner, repo = parts
    if repo.endswith(".git"):
        repo = repo[:-4]
    if not OWNER_RE.fullmatch(owner) or not REPO_RE.fullmatch(repo) or repo in {".", ".."}:
        raise GitHubHandoffError("Repository owner or name is invalid.")
    return f"{owner}/{repo}"


def verify_repository_metadata(locator: str, metadata: dict[str, Any]) -> dict[str, Any]:
    """Validate fetched GitHub repository metadata; this does not prove write access."""
    expected = normalize_repository_locator(locator)
    if not isinstance(metadata, dict):
        raise GitHubHandoffError("GitHub repository metadata must be an object.")
    actual = metadata.get("full_name")
    if not isinstance(actual, str) or actual.casefold() != expected.casefold():
        raise GitHubHandoffError("Fetched repository identity does not match the supplied URL.")
    if metadata.get("archived") is True or metadata.get("disabled") is True:
        raise GitHubHandoffError("Archived or disabled repositories cannot be modified.")
    default_branch = metadata.get("default_branch")
    if not isinstance(default_branch, str) or not default_branch.strip():
        raise GitHubHandoffError("Repository has no initialized default branch; create an initial commit first.")
    permissions = metadata.get("permissions")
    push_permission = permissions.get("push") if isinstance(permissions, dict) else None
    return {
        "repository": expected,
        "default_branch": default_branch,
        "visibility": metadata.get("visibility", "unknown"),
        "archived": False,
        "read_metadata_verified": True,
        "write_permission": "confirmed" if push_permission is True else "unknown",
        "write_permission_note": (
            "Metadata reports push permission."
            if push_permission is True
            else "Read access does not prove write access; verify with an authorized GitHub write operation before claiming publication."
        ),
    }


def working_branch_name(mode: str, project_id: str) -> str:
    """Create a predictable isolated branch name without touching a default branch."""
    if mode not in {"create", "modify"}:
        raise GitHubHandoffError("Mode must be create or modify.")
    if not isinstance(project_id, str) or not PROJECT_RE.fullmatch(project_id):
        raise GitHubHandoffError("project_id must be a lowercase Lumos project slug.")
    return f"lumos/{mode}-{project_id}"


def validate_base_commit(commit_sha: str) -> str:
    if not isinstance(commit_sha, str) or not SHA_RE.fullmatch(commit_sha):
        raise GitHubHandoffError("A verified 40-character base commit SHA is required.")
    return commit_sha.lower()


def build_publication_manifest(source_root: str | Path) -> list[dict[str, str]]:
    """Create a deterministic UTF-8 manifest; reject symlinks, unsafe paths and secrets."""
    root = Path(source_root).resolve()
    if not root.is_dir():
        raise GitHubHandoffError("Generated source root must be an existing directory.")
    manifest: list[dict[str, str]] = []
    for path in sorted(root.rglob("*")):
        if path.is_symlink():
            raise GitHubHandoffError(f"Symbolic links are not publishable: {path}")
        if not path.is_file():
            continue
        relative = path.relative_to(root).as_posix()
        pure = PurePosixPath(relative)
        if pure.is_absolute() or any(part in {"", ".", "..", ".git"} for part in pure.parts):
            raise GitHubHandoffError(f"Unsafe source path: {relative}")
        try:
            content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError) as error:
            raise GitHubHandoffError(f"Source file is not readable UTF-8 text: {relative}") from error
        if any(pattern.search(content) for pattern in SECRET_PATTERNS):
            raise GitHubHandoffError(f"Possible credential detected in source file: {relative}")
        encoded = content.encode("utf-8")
        manifest.append({
            "path": relative,
            "content": content,
            "sha256": hashlib.sha256(encoded).hexdigest(),
        })
    if not manifest:
        raise GitHubHandoffError("Generated source directory contains no publishable files.")
    return manifest


def pull_request_body(
    *,
    purpose: str,
    repository: str,
    base_branch: str,
    head_branch: str,
    base_commit: str,
    checks_passed: list[str],
    checks_skipped: list[str],
    known_limitations: list[str],
) -> str:
    """Render an evidence-bounded PR description from observed outcomes."""
    repo = normalize_repository_locator(repository)
    base_sha = validate_base_commit(base_commit)
    if not purpose.strip():
        raise GitHubHandoffError("Pull request purpose is required.")
    if not base_branch.strip() or not head_branch.strip() or base_branch == head_branch:
        raise GitHubHandoffError("Distinct base and working branches are required.")
    def bullets(values: list[str]) -> str:
        return "\n".join(f"- {item}" for item in values) if values else "- None reported"
    return (
        f"## Purpose\n{purpose.strip()}\n\n"
        f"## Repository and provenance\n- Repository: {repo}\n"
        f"- Base: `{base_branch}` (`{base_sha}`)\n"
        f"- Working branch: `{head_branch}`\n\n"
        f"## Checks actually passed\n{bullets(checks_passed)}\n\n"
        f"## Checks skipped or unavailable\n{bullets(checks_skipped)}\n\n"
        f"## Known limitations\n{bullets(known_limitations)}\n\n"
        "No merge, release or deployment is performed by this pull request."
    )


def validate_remote_change_bundle(
    expected_base_commit: str,
    observed_base_commit: str,
    files: list[dict[str, Any]],
    *,
    max_files: int = 200,
    max_file_bytes: int = 1_000_000,
) -> list[dict[str, str]]:
    """Validate a reviewed remote change set against the exact inspected base SHA.

    This is a local pre-publication gate. It does not create a GitHub commit or prove
    that a remote branch still points at the inspected base; ChatGPT must re-fetch
    and compare the branch head immediately before publication.
    """
    expected = validate_base_commit(expected_base_commit)
    observed = validate_base_commit(observed_base_commit)
    if expected != observed:
        raise GitHubHandoffError("Repository base changed after inspection; rebuild the change set.")
    if not isinstance(files, list) or not files or len(files) > max_files:
        raise GitHubHandoffError(f"Change set must contain between 1 and {max_files} files.")
    manifest: list[dict[str, str]] = []
    seen: set[str] = set()
    for item in files:
        if not isinstance(item, dict):
            raise GitHubHandoffError("Every change entry must be an object.")
        path = item.get("path")
        content = item.get("content")
        mode = item.get("mode", "100644")
        if not isinstance(path, str) or not path or not isinstance(content, str):
            raise GitHubHandoffError("Every change requires a relative path and UTF-8 text content.")
        pure = PurePosixPath(path)
        if (
            pure.is_absolute()
            or "\\" in path
            or any(part in {"", ".", "..", ".git"} for part in pure.parts)
            or path.startswith("/")
        ):
            raise GitHubHandoffError(f"Unsafe publication path: {path!r}")
        if path in seen:
            raise GitHubHandoffError(f"Duplicate publication path: {path}")
        seen.add(path)
        if mode not in {"100644", "100755"}:
            raise GitHubHandoffError(f"Unsupported Git file mode for {path}: {mode}")
        encoded = content.encode("utf-8")
        if len(encoded) > max_file_bytes:
            raise GitHubHandoffError(f"File exceeds publication size limit: {path}")
        if any(pattern.search(content) for pattern in SECRET_PATTERNS):
            raise GitHubHandoffError(f"Possible credential detected in publication file: {path}")
        manifest.append({
            "path": path,
            "content": content,
            "sha256": hashlib.sha256(encoded).hexdigest(),
            "mode": mode,
        })
    return sorted(manifest, key=lambda entry: entry["path"])
