#!/usr/bin/env python3
"""Heuristic repository secret scan for committed credential literals."""
from __future__ import annotations
import math, re, subprocess
from pathlib import Path

CREDENTIAL_ASSIGNMENT = re.compile(
    r"""(?i)\b(?:api[_-]?key|client[_-]?secret|secret|password|passwd|auth[_-]?token|session[_-]?token|access[_-]?token|token)\b\s*[:=]\s*["']([A-Za-z0-9_./+=-]{20,})["']"""
)
PRIVATE_KEY = re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")
AWS_ACCESS_KEY = re.compile(r"\bAKIA[0-9A-Z]{16}\b")
GITHUB_TOKEN = re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{50,})\b")
PLACEHOLDERS = ("example", "sample", "changeme", "change-me", "your_", "replace_", "placeholder")

def entropy(value: str) -> float:
    if not value: return 0.0
    return -sum((value.count(c)/len(value))*math.log2(value.count(c)/len(value)) for c in set(value))

def scan_text(path: str, content: str) -> list[str]:
    findings = []
    if PRIVATE_KEY.search(content): findings.append(f"{path}: private-key PEM marker")
    if AWS_ACCESS_KEY.search(content): findings.append(f"{path}: AWS access-key pattern")
    if GITHUB_TOKEN.search(content): findings.append(f"{path}: GitHub token pattern")
    for match in CREDENTIAL_ASSIGNMENT.finditer(content):
        value = match.group(1)
        if not any(marker in value.lower() for marker in PLACEHOLDERS) and entropy(value) >= 3.5:
            findings.append(f"{path}: high-entropy credential assigned to a secret-like name")
    return findings

def scan_repository(root: Path) -> list[str]:
    listing = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], check=True, stdout=subprocess.PIPE)
    findings = []
    for item in listing.stdout.split(b"\0"):
        if not item: continue
        path = root / item.decode("utf-8")
        if not path.is_file(): continue
        try: content = path.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError): continue
        findings.extend(scan_text(path.relative_to(root).as_posix(), content))
    return findings

def main() -> int:
    root = Path(__file__).resolve().parents[3]
    findings = scan_repository(root)
    if findings:
        print("FAIL: possible committed secrets found")
        print("\n".join(findings))
        return 1
    print("PASS: no committed secret patterns found (heuristic scan)")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
