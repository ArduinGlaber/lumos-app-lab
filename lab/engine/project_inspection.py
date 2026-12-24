"""Read-only source repository inventory for safe existing-project changes."""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

IGNORED = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", ".gradle", "build", "dist", "target"}
MAX_FILES = 30_000
MAX_FILE_BYTES = 2 * 1024 * 1024
STACK_MARKERS = {
    "python": {"pyproject.toml", "requirements.txt", "Pipfile", "setup.py"},
    "javascript": {"package.json", "vite.config.js", "vite.config.ts"},
    "typescript": {"tsconfig.json"},
    "android": {"settings.gradle", "settings.gradle.kts", "AndroidManifest.xml"},
    "flutter": {"pubspec.yaml"},
    "rust": {"Cargo.toml"},
    "go": {"go.mod"},
}


def inspect_project(root: str | Path) -> dict[str, Any]:
    """Inventory a local project without executing project scripts or following symlinks."""
    base = Path(root).resolve()
    if not base.is_dir():
        raise ValueError(f"Project root is not a directory: {base}")
    files = []
    markers: set[str] = set()
    skipped = {"symlinks": 0, "oversized": 0, "unreadable": 0}
    for current, dirs, names in os.walk(base, followlinks=False):
        dirs[:] = sorted(name for name in dirs if name not in IGNORED and not (Path(current) / name).is_symlink())
        for name in sorted(names):
            path = Path(current) / name
            if path.is_symlink():
                skipped["symlinks"] += 1
                continue
            relative = path.relative_to(base).as_posix()
            markers.add(name)
            try:
                stat = path.stat()
                if stat.st_size > MAX_FILE_BYTES:
                    skipped["oversized"] += 1
                    continue
                data = path.read_bytes()
            except OSError:
                skipped["unreadable"] += 1
                continue
            try:
                data.decode("utf-8")
                text_file = True
            except UnicodeDecodeError:
                text_file = False
            files.append({
                "path": relative,
                "size": len(data),
                "sha256": hashlib.sha256(data).hexdigest(),
                "text": text_file,
                "extension": path.suffix.lower(),
            })
            if len(files) > MAX_FILES:
                raise ValueError(f"Project contains more than {MAX_FILES} inspectable files.")
    detected = sorted(stack for stack, names in STACK_MARKERS.items() if markers.intersection(names))
    git = {"available": False, "branch": None, "head": None, "dirty": None}
    if (base / ".git").exists():
        def run(*args: str) -> str:
            result = subprocess.run(["git", *args], cwd=base, capture_output=True, text=True, timeout=10, check=False)
            if result.returncode:
                raise ValueError((result.stderr or result.stdout).strip())
            return result.stdout.strip()
        try:
            git = {"available": True, "branch": run("branch", "--show-current"), "head": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}
        except (OSError, subprocess.SubprocessError, ValueError):
            git["inspection_error"] = "Git metadata could not be read"
    extensions: dict[str, int] = {}
    for item in files:
        ext = item["extension"] or "[no extension]"
        extensions[ext] = extensions.get(ext, 0) + 1
    return {
        "report_version": 1,
        "root": str(base),
        "file_count": len(files),
        "detected_stacks": detected,
        "extension_counts": dict(sorted(extensions.items())),
        "git": git,
        "skipped": skipped,
        "files": files,
        "modification_readiness": {
            "status": "inventory_ready",
            "base_revision_known": bool(git.get("head")),
            "tests_executed": False,
            "recommended_next_step": "Translate the requested change into acceptance criteria, inspect the relevant files and tests, then prepare a reviewed patch against this exact revision.",
        },
    }


def write_report(report: dict[str, Any], destination: str | Path) -> None:
    Path(destination).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8")
