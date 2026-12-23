"""Safe, bounded inspection of an existing local Git repository.

This module reads repository metadata and selected text sources only. It never
executes project code, follows no repository-provided commands, and is limited
to an operator-configured repository root.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
from pathlib import Path
from typing import Any

MAX_FILES = 16
MAX_FILE_BYTES = 12_000
MAX_TOTAL_CHARS = 24_000
ALLOWED_SUFFIXES = {
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".html", ".css",
    ".scss", ".json", ".toml", ".yaml", ".yml", ".gradle", ".kts", ".java",
    ".kt", ".md", ".xml", ".properties", ".sh", ".sql", ".go", ".rs", ".cs",
    ".swift", ".dart", ".rb", ".php", ".vue", ".svelte",
}
EXCLUDED_PARTS = {
    ".git", ".hg", ".svn", "node_modules", "vendor", "dist", "build",
    ".gradle", ".idea", ".venv", "venv", "__pycache__", "coverage",
}
SENSITIVE_NAME = re.compile(
    r"(^|/)(\.env($|\.)|.*(secret|credential|private.?key|keystore|"
    r"\.pem$|\.p12$|\.pfx$|id_rsa|id_ed25519).*)",
    re.IGNORECASE,
)
SECRET_CONTENT = re.compile(
    r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----|"
    r"\b(?:api[_-]?key|access[_-]?token|client[_-]?secret|password)\s*[:=]\s*['\"][^'\"]{8,}",
    re.IGNORECASE,
)

def _git(root: Path, *args: str) -> str:
    try:
        result = subprocess.run(
            ["git", *args], cwd=root, capture_output=True, text=True,
            timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as error:
        raise ValueError("Git could not inspect the selected repository.") from error
    if result.returncode:
        raise ValueError("The selected directory is not a readable Git repository.")
    return result.stdout.strip()

def _inside(path: Path, root: Path) -> bool:
    return path == root or root in path.parents

def _detect_stacks(paths: list[str]) -> list[str]:
    names = set(paths)
    detected = []
    if "pyproject.toml" in names or "requirements.txt" in names or "setup.py" in names:
        detected.append("python")
    if "package.json" in names:
        detected.append("javascript-typescript")
    if "Cargo.toml" in names:
        detected.append("rust")
    if "go.mod" in names:
        detected.append("go")
    if any(name.endswith((".gradle", ".gradle.kts")) or name in {"settings.gradle", "settings.gradle.kts"} for name in names):
        detected.append("android-gradle")
    if "pubspec.yaml" in names:
        detected.append("flutter-dart")
    if any(name.endswith(".csproj") for name in names):
        detected.append("dotnet")
    if not detected:
        detected.append("unknown-or-custom")
    return detected

def inspect_existing_project(
    repository_path: str,
    goal: str,
    repositories_root: str | Path | None = None,
    environ: dict[str, str] | None = None,
) -> dict[str, Any]:
    """Inspect a local Git project without running or modifying its contents."""
    env = os.environ if environ is None else environ
    configured_root = repositories_root or env.get("LUMOS_REPOSITORIES_DIR")
    if not configured_root:
        configured_root = env.get("LUMOS_PROJECTS_DIR") or (
            Path.home() / ".local" / "share" / "lumos-app-lab" / "projects"
        )
    allowed_root = Path(configured_root).expanduser().resolve()
    if not allowed_root.exists() or not allowed_root.is_dir():
        raise ValueError("The configured LUMOS_REPOSITORIES_DIR must exist and be a directory.")
    selected = Path(repository_path).expanduser().resolve()
    if not _inside(selected, allowed_root):
        raise ValueError("Repository is outside the configured LUMOS_REPOSITORIES_DIR.")
    if not selected.exists() or not selected.is_dir():
        raise ValueError("Repository path must be an existing directory.")
    root = Path(_git(selected, "rev-parse", "--show-toplevel")).resolve()
    if not _inside(root, allowed_root):
        raise ValueError("Git repository root is outside the configured LUMOS_REPOSITORIES_DIR.")
    if not isinstance(goal, str) or not goal.strip() or len(goal) > 4_000:
        raise ValueError("The requested modification goal must contain 1–4,000 characters.")

    branch = _git(root, "branch", "--show-current") or "(detached HEAD)"
    commit = _git(root, "rev-parse", "HEAD")
    status = _git(root, "status", "--short")
    raw_paths = _git(root, "ls-files", "--cached", "--others", "--exclude-standard").splitlines()
    paths = []
    for item in raw_paths:
        path = Path(item)
        if any(part in EXCLUDED_PARTS for part in path.parts):
            continue
        if SENSITIVE_NAME.search(item.replace("\\", "/")):
            continue
        if path.suffix.lower() not in ALLOWED_SUFFIXES and path.name not in {
            "Dockerfile", "Makefile", "requirements.txt", "Gemfile", "go.mod",
            "Cargo.toml", "pubspec.yaml", "package-lock.json",
        }:
            continue
        paths.append(item.replace("\\", "/"))
    paths.sort(key=lambda item: (
        0 if Path(item).name.lower() in {
            "readme.md", "pyproject.toml", "package.json", "build.gradle",
            "settings.gradle", "settings.gradle.kts", "cargo.toml", "go.mod",
        } else 1,
        item.count("/"),
        item.casefold(),
    ))

    inspected = []
    total_chars = 0
    omitted = max(0, len(paths) - MAX_FILES)
    for relative in paths:
        if len(inspected) >= MAX_FILES or total_chars >= MAX_TOTAL_CHARS:
            omitted += 1
            continue
        candidate = (root / relative).resolve()
        if not _inside(candidate, root) or not candidate.is_file():
            omitted += 1
            continue
        try:
            raw = candidate.read_bytes()
        except OSError:
            omitted += 1
            continue
        if len(raw) > MAX_FILE_BYTES or b"\x00" in raw:
            omitted += 1
            continue
        try:
            source = raw.decode("utf-8")
        except UnicodeDecodeError:
            omitted += 1
            continue
        if SECRET_CONTENT.search(source):
            omitted += 1
            continue
        remaining = MAX_TOTAL_CHARS - total_chars
        if len(source) > remaining:
            source = source[:remaining]
            omitted += 1
        inspected.append({"path": relative, "content": source})
        total_chars += len(source)
    return {
        "status": "inspected",
        "repository_path": str(root),
        "branch": branch,
        "commit_sha": commit,
        "working_tree_changes": status.splitlines()[:100],
        "detected_stacks": _detect_stacks(paths),
        "file_count": len(paths),
        "files_inspected": len(inspected),
        "files_omitted": omitted,
        "goal": goal.strip(),
        "files": inspected,
        "safety": {
            "project_code_executed": False,
            "repository_modified": False,
            "credentials_or_sensitive_named_files_included": False,
            "limits": {
                "max_files": MAX_FILES,
                "max_file_bytes": MAX_FILE_BYTES,
                "max_total_characters": MAX_TOTAL_CHARS,
            },
        },
    }

def inspect_existing_project_tool_definition() -> list[dict[str, Any]]:
    return [{
        "type": "function",
        "function": {
            "name": "inspect_existing_project",
            "description": (
                "Inspect an existing local Git repository before discussing a requested modification. "
                "Use only when the user explicitly asks to inspect or modify an existing project and "
                "provides its local repository path. This tool reads bounded source context and does not modify files."
            ),
            "parameters": {
                "type": "object",
                "properties": {
                    "repository_path": {"type": "string", "description": "Absolute path to the local Git repository, inside LUMOS_REPOSITORIES_DIR."},
                    "goal": {"type": "string", "description": "The user's requested change, in plain language."},
                },
                "required": ["repository_path", "goal"],
                "additionalProperties": False,
            },
        },
    }]
