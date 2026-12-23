#!/usr/bin/env python3
"""Inspect APK structure and report recoverable assets without claiming source recovery."""
from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path
from typing import Any


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _run_tool(command: list[str]) -> dict[str, Any]:
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=30, check=False)
        return {
            "available": True,
            "returncode": result.returncode,
            "stdout": result.stdout[:200_000],
            "stderr": result.stderr[:20_000],
        }
    except (OSError, subprocess.TimeoutExpired) as error:
        return {"available": False, "error": str(error)}


def _tool_path(*names: str) -> str | None:
    for name in names:
        found = shutil.which(name)
        if found:
            return found
    return None


def inspect_apk(apk_path: Path) -> dict[str, Any]:
    apk_path = Path(apk_path)
    if not apk_path.is_file():
        raise ValueError(f"APK file does not exist: {apk_path}")

    try:
        archive = zipfile.ZipFile(apk_path)
    except (OSError, zipfile.BadZipFile) as error:
        raise ValueError(f"File is not a readable APK/ZIP archive: {error}") from error

    with archive:
        names = archive.namelist()
        bad_entry = archive.testzip()
        if bad_entry:
            raise ValueError(f"APK ZIP integrity check failed at entry: {bad_entry}")
        infos = {item.filename: item.file_size for item in archive.infolist()}
        dex = sorted(
            ({"path": name, "size_bytes": infos[name]} for name in names if re.fullmatch(r"classes\d*\.dex", name)),
            key=lambda item: item["path"],
        )
        native_libs = [
            {"path": name, "size_bytes": infos[name]}
            for name in names if name.startswith("lib/") and name.endswith(".so")
        ]
        abis = sorted({
            parts[1] for name in names
            if name.startswith("lib/") and (parts := name.split("/")) and len(parts) >= 3
        })
        assets = [
            {"path": name, "size_bytes": infos[name]}
            for name in names if name.startswith("assets/")
        ]
        resources = [
            {"path": name, "size_bytes": infos[name]}
            for name in names if name.startswith("res/")
        ]
        manifest_present = "AndroidManifest.xml" in infos
        resource_table_present = "resources.arsc" in infos
        v1_signing_entries = [
            name for name in names
            if name.startswith("META-INF/") and name.endswith((".RSA", ".DSA", ".EC", ".SF"))
        ]
        nested_app = None
        nested_path = "assets/chaquopy/app.imy"
        if nested_path in infos:
            try:
                with zipfile.ZipFile(io.BytesIO(archive.read(nested_path))) as nested:
                    nested_infos = nested.infolist()
                    nested_app = {
                        "path": nested_path,
                        "entries": [
                            {"path": item.filename, "size_bytes": item.file_size}
                            for item in nested_infos
                        ],
                        "python_source_files": [
                            item.filename for item in nested_infos if item.filename.endswith(".py")
                        ],
                        "python_bytecode_files": [
                            item.filename for item in nested_infos if item.filename.endswith(".pyc")
                        ],
                        "web_assets": [
                            item.filename for item in nested_infos
                            if item.filename.endswith((".html", ".css", ".js"))
                        ],
                    }
            except zipfile.BadZipFile:
                nested_app = {"path": nested_path, "error": "Nested app.imy is not a ZIP archive."}

    aapt = _tool_path("aapt")
    apkanalyzer = _tool_path("apkanalyzer")
    apksigner = _tool_path("apksigner")
    manifest_tool = None
    manifest_report = {"parsed": False, "reason": "Neither aapt nor apkanalyzer is available."}
    if aapt:
        manifest_tool = aapt
        result = _run_tool([aapt, "dump", "badging", str(apk_path)])
        if result.get("returncode") == 0:
            output = result["stdout"]
            package_match = re.search(r"^package: name='([^']+)'", output, re.MULTILINE)
            sdk_match = re.search(r"^sdkVersion:'([^']+)'", output, re.MULTILINE)
            target_match = re.search(r"^targetSdkVersion:'([^']+)'", output, re.MULTILINE)
            manifest_report = {
                "parsed": True,
                "tool": "aapt",
                "package": package_match.group(1) if package_match else None,
                "min_sdk": sdk_match.group(1) if sdk_match else None,
                "target_sdk": target_match.group(1) if target_match else None,
                "raw": output[:100_000],
            }
        else:
            manifest_report = {"parsed": False, "tool": "aapt", "result": result}
    elif apkanalyzer:
        manifest_tool = apkanalyzer
        result = _run_tool([apkanalyzer, "manifest", "print", str(apk_path)])
        manifest_report = {
            "parsed": result.get("returncode") == 0,
            "tool": "apkanalyzer",
            "raw": result.get("stdout", ""),
            "stderr": result.get("stderr", ""),
        }

    signature_report = (
        _run_tool([apksigner, "verify", "--verbose", "--print-certs", str(apk_path)])
        if apksigner else {"available": False, "reason": "apksigner is not installed."}
    )

    python_runtime = any("libpython3" in item["path"] for item in native_libs)
    sqlite_runtime = any("sqlite3" in item["path"] for item in native_libs)
    report = {
        "report_version": 1,
        "apk": {
            "file_name": apk_path.name,
            "size_bytes": apk_path.stat().st_size,
            "sha256": _sha256(apk_path),
            "zip_integrity": "ok",
            "entry_count": len(names),
        },
        "structure": {
            "manifest_present": manifest_present,
            "manifest_size_bytes": infos.get("AndroidManifest.xml"),
            "resource_table_present": resource_table_present,
            "resource_entry_count": len(resources),
            "dex_files": dex,
            "native_libraries": native_libs,
            "abis": abis,
            "assets": assets,
            "v1_signing_entries": v1_signing_entries,
        },
        "manifest_report": manifest_report,
        "signature_report": signature_report,
        "runtime_indicators": {
            "chaquopy_assets_present": any(name.startswith("assets/chaquopy/") for name in names),
            "python_native_runtime_present": python_runtime,
            "sqlite_native_runtime_present": sqlite_runtime,
        },
        "nested_application_payload": nested_app,
        "recovery_assessment": {
            "web_assets_recoverable": bool(nested_app and nested_app.get("web_assets")),
            "python_source_recoverable": bool(nested_app and nested_app.get("python_source_files")),
            "python_bytecode_present": bool(nested_app and nested_app.get("python_bytecode_files")),
            "original_source_recovery_guaranteed": False,
            "limitations": [
                "DEX contains compiled Android bytecode, not the original Kotlin/Java source project.",
                "Python .pyc files are bytecode and are not equivalent to the original Python source.",
                "Binary manifest details require aapt or apkanalyzer.",
                "APK signature and certificate details require apksigner.",
                "A structural inspection does not recreate Gradle configuration, dependency locks, signing keys or original repository history.",
            ],
        },
        "tooling": {
            "aapt": bool(aapt),
            "apkanalyzer": bool(apkanalyzer),
            "apksigner": bool(apksigner),
            "manifest_tool": manifest_tool,
        },
    }
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("apk", type=Path, help="APK file to inspect.")
    parser.add_argument("--out", type=Path, help="Optional JSON report output path.")
    args = parser.parse_args()
    try:
        report = inspect_apk(args.apk)
        rendered = json.dumps(report, indent=2, ensure_ascii=False) + "\n"
        if args.out:
            args.out.parent.mkdir(parents=True, exist_ok=True)
            args.out.write_text(rendered, encoding="utf-8")
        print(rendered, end="")
        return 0
    except ValueError as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    raise SystemExit(main())
