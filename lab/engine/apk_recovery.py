"""Conservative APK inspection and partial-recovery inventory.

This module never executes APK contents. Binary manifest metadata is decoded selectively;
compiled resources and bytecode are inventoried, not presented as original source.
"""
from __future__ import annotations

import hashlib
import json
import re
import zipfile
from pathlib import PurePosixPath
from typing import Any

from axml_manifest import BinaryXmlError, decode_binary_manifest

MAX_ENTRIES = 20_000
MAX_TOTAL_UNCOMPRESSED = 512 * 1024 * 1024
MAX_MEMBER_SIZE = 64 * 1024 * 1024
SOURCE_SUFFIXES = {".py", ".js", ".mjs", ".html", ".css", ".java", ".kt", ".kts", ".dart", ".xml", ".json", ".properties", ".gradle"}
DEX_STRING = re.compile(rb"[ -~]{6,}")


class ApkInspectionError(ValueError):
    """Raised when an APK is invalid or exceeds safe inspection limits."""


def _safe_member(name: str) -> bool:
    path = PurePosixPath(name)
    return not path.is_absolute() and bool(path.parts) and all(part not in {"", ".", ".."} for part in path.parts) and "\\" not in name


def _classify(name: str) -> str:
    lower = name.lower()
    if lower == "androidmanifest.xml":
        return "manifest"
    if lower == "resources.arsc":
        return "compiled_resources"
    if re.fullmatch(r"classes(?:[0-9]+)?\.dex", lower):
        return "bytecode"
    if lower.startswith("assets/"):
        return "assets"
    if lower.startswith("res/"):
        return "resources"
    if lower.startswith("lib/") and lower.endswith(".so"):
        return "native_library"
    if lower.startswith("meta-inf/"):
        return "signing_metadata"
    if lower.startswith("kotlin/"):
        return "kotlin_runtime"
    return "other"


def inspect_apk(path: str) -> dict[str, Any]:
    """Inspect APK structure, checksums and recoverable text; never run packaged code."""
    try:
        archive = zipfile.ZipFile(path, "r")
    except (OSError, zipfile.BadZipFile) as exc:
        raise ApkInspectionError(f"Cannot open APK as a valid ZIP archive: {exc}") from exc

    with archive:
        infos = archive.infolist()
        if len(infos) > MAX_ENTRIES:
            raise ApkInspectionError(f"APK contains too many entries ({len(infos)} > {MAX_ENTRIES}).")
        total = sum(item.file_size for item in infos)
        if total > MAX_TOTAL_UNCOMPRESSED:
            raise ApkInspectionError("APK exceeds the maximum expanded inspection size.")
        entries = []
        source_candidates = []
        dex_strings: list[str] = []
        manifest = None
        for info in infos:
            if not _safe_member(info.filename):
                raise ApkInspectionError(f"Unsafe archive path rejected: {info.filename!r}")
            if info.file_size > MAX_MEMBER_SIZE:
                raise ApkInspectionError(f"Archive member exceeds size limit: {info.filename}")
            if info.is_dir():
                continue
            category = _classify(info.filename)
            item = {"path": info.filename, "size": info.file_size, "compressed_size": info.compress_size, "category": category}
            entries.append(item)
            suffix = PurePosixPath(info.filename).suffix.lower()
            if suffix in SOURCE_SUFFIXES and category in {"assets", "other"}:
                source_candidates.append(info.filename)
            if category == "manifest":
                raw = archive.read(info)
                manifest = {"encoding": "text" if raw.lstrip().startswith(b"<") else "android-binary-xml", "size": len(raw)}
                if manifest["encoding"] == "text":
                    try:
                        import xml.etree.ElementTree as ET
                        root = ET.fromstring(raw)
                        manifest["root_tag"] = root.tag
                        manifest["package"] = root.attrib.get("package")
                        manifest["requested_permissions"] = sorted({
                            item.attrib.get("{http://schemas.android.com/apk/res/android}name")
                            for item in root.findall("uses-permission")
                            if item.attrib.get("{http://schemas.android.com/apk/res/android}name")
                        })
                    except ET.ParseError:
                        manifest["encoding"] = "unparsed-text-xml"
                else:
                    try:
                        manifest.update(decode_binary_manifest(raw))
                    except BinaryXmlError as exc:
                        manifest["decode_error"] = str(exc)
            if category == "bytecode":
                raw = archive.read(info)
                for match in DEX_STRING.findall(raw):
                    value = match.decode("ascii", errors="ignore")
                    if len(value) >= 6 and value not in dex_strings:
                        dex_strings.append(value)
                        if len(dex_strings) >= 500:
                            break

        names = [item["path"] for item in entries]
        has_manifest = "AndroidManifest.xml" in names
        has_dex = any(item["category"] == "bytecode" for item in entries)
        digest = hashlib.sha256()
        with open(path, "rb") as source:
            for chunk in iter(lambda: source.read(1024 * 1024), b""):
                digest.update(chunk)
        recoverable = bool(source_candidates)
        return {
            "report_version": 1,
            "input": {"name": PurePosixPath(path).name, "sha256": digest.hexdigest(), "size": __import__("os").path.getsize(path)},
            "format": "android-apk" if has_manifest else "zip-not-confirmed-apk",
            "manifest": manifest,
            "summary": {
                "entry_count": len(entries),
                "expanded_size": total,
                "has_manifest": has_manifest,
                "has_dex_bytecode": has_dex,
                "has_compiled_resources": "resources.arsc" in names,
                "native_libraries": sum(item["category"] == "native_library" for item in entries),
                "source_candidates": len(source_candidates),
            },
            "inventory": entries,
            "recoverable_source_candidates": source_candidates,
            "sampled_dex_strings": dex_strings[:200],
            "recovery_assessment": {
                "status": "partial_source_candidates_found" if recoverable else "binary_reconstruction_required",
                "original_source_recovered": False,
                "limitations": [
                    "DEX bytecode is not the original source code.",
                    "Binary AndroidManifest.xml is decoded for selected metadata only; resources.arsc remains inventoried but is not decoded by this dependency-free inspector.",
                    "Obfuscated, encrypted, packed or dynamically downloaded code may not be represented by this inventory.",
                    "No APK code is executed and no signing identity is trusted by this report.",
                ],
            },
        }


def write_report(report: dict[str, Any], destination: str) -> None:
    from pathlib import Path
    Path(destination).write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def recover_apk(path: str, output_dir: str, *, use_jadx: bool = False, use_apktool: bool = False) -> dict[str, Any]:
    """Extract assets and optionally run explicitly requested JADX/Apktool parsers."""
    import os
    import shutil
    import subprocess
    from pathlib import Path

    apk_path = Path(path).resolve()
    report = inspect_apk(str(apk_path))
    destination = Path(output_dir).resolve()
    if destination.exists() and not destination.is_dir():
        raise ApkInspectionError(f"Recovery output path is not a directory: {destination}")
    if destination.exists() and any(destination.iterdir()):
        raise ApkInspectionError(f"Recovery output directory is not empty: {destination}")
    destination.mkdir(parents=True, exist_ok=True)
    roots = {
        "assets": destination / "recovered" / "source_candidates",
        "resources": destination / "recovered" / "packaged_resources",
        "compiled": destination / "recovered" / "compiled_components",
    }
    extracted: list[dict[str, Any]] = []
    try:
        with zipfile.ZipFile(path, "r") as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                if not _safe_member(info.filename):
                    raise ApkInspectionError(f"Unsafe archive path rejected: {info.filename!r}")
                mode = (info.external_attr >> 16) & 0xFFFF
                if mode and (mode & 0o170000) == 0o120000:
                    raise ApkInspectionError(f"Symbolic link entry rejected: {info.filename!r}")
                if info.file_size > MAX_MEMBER_SIZE:
                    raise ApkInspectionError(f"Archive member exceeds size limit: {info.filename}")
                category = _classify(info.filename)
                if category == "assets":
                    root = roots["assets"]
                elif category == "resources":
                    root = roots["resources"]
                elif category in {"manifest", "compiled_resources", "bytecode", "native_library"}:
                    root = roots["compiled"]
                else:
                    continue
                relative = PurePosixPath(info.filename)
                target = (root / Path(*relative.parts)).resolve()
                if root.resolve() not in target.parents:
                    raise ApkInspectionError(f"Extraction path escaped output root: {info.filename!r}")
                target.parent.mkdir(parents=True, exist_ok=True)
                digest = hashlib.sha256()
                with archive.open(info, "r") as source, target.open("wb") as output:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        output.write(chunk)
                        digest.update(chunk)
                extracted.append({
                    "archive_path": info.filename,
                    "recovered_path": target.relative_to(destination).as_posix(),
                    "size": target.stat().st_size,
                    "sha256": digest.hexdigest(),
                    "category": category,
                })
    except (OSError, zipfile.BadZipFile, RuntimeError) as exc:
        raise ApkInspectionError(f"APK extraction failed safely: {exc}") from exc

    tool_results: dict[str, Any] = {}
    tool_home = destination / ".tool-home"
    tool_env = {"PATH": os.environ.get("PATH", ""), "HOME": str(tool_home)}
    if use_jadx or use_apktool:
        tool_home.mkdir(exist_ok=True)
    for requested, tool_name, command in (
        (use_jadx, "jadx", lambda executable: [executable, "-d", str(destination / "decompiled"), str(apk_path)]),
        (use_apktool, "apktool", lambda executable: [executable, "d", "-f", "-o", str(destination / "apktool"), str(apk_path)]),
    ):
        if not requested:
            continue
        executable = shutil.which(tool_name)
        if not executable:
            tool_results[tool_name] = {"status": "unavailable", "reason": f"{tool_name} executable not found"}
            continue
        try:
            result = subprocess.run(
                command(executable), cwd=str(destination), env=tool_env,
                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                timeout=300, check=False,
            )
            tool_results[tool_name] = {
                "status": "success" if result.returncode == 0 else "failed",
                "return_code": result.returncode,
                "output_directory": "decompiled" if tool_name == "jadx" else "apktool",
            }
            if tool_name == "apktool" and result.returncode == 0:
                rebuilt = destination / "apktool-rebuilt.apk"
                build_result = subprocess.run(
                    [executable, "b", str(destination / "apktool"), "-o", str(rebuilt)],
                    cwd=str(destination), env=tool_env,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                    timeout=300, check=False,
                )
                build_ok = build_result.returncode == 0 and rebuilt.is_file()
                tool_results["apktool_build"] = {
                    "status": "success" if build_ok else "failed",
                    "return_code": build_result.returncode,
                    "artifact": rebuilt.name if build_ok else None,
                    "sha256": hashlib.sha256(rebuilt.read_bytes()).hexdigest() if build_ok else None,
                }
        except subprocess.TimeoutExpired:
            tool_results[tool_name] = {"status": "timeout", "timeout_seconds": 300}
        except OSError as exc:
            tool_results[tool_name] = {"status": "failed", "reason": str(exc)[:300]}

    if tool_home.exists():
        import shutil
        shutil.rmtree(tool_home, ignore_errors=True)
    report["recovery_tools"] = tool_results
    report["recovery_assessment"]["decompiled_sources_available"] = tool_results.get("jadx", {}).get("status") == "success"
    report["recovery_assessment"]["decoded_resources_available"] = tool_results.get("apktool", {}).get("status") == "success"
    report["recovery_assessment"]["apktool_project_rebuildable"] = tool_results.get("apktool_build", {}).get("status") == "success"
    report["extraction"] = {
        "files_extracted": len(extracted),
        "files": extracted,
        "source_candidates_extracted": sum(PurePosixPath(item["archive_path"]).suffix.lower() in SOURCE_SUFFIXES for item in extracted),
        "buildable_project_reconstructed": False,
        "status": "assets_and_binary_components_extracted" if extracted else "inventory_only",
    }
    report["recovery_assessment"]["buildable_project_reconstructed"] = False
    report["recovery_assessment"]["limitations"].extend([
        "Packaged assets and compiled components were extracted without executing them.",
        "A buildable project requires reconstruction of application logic, resources, dependencies and build configuration.",
        "Original Java/Kotlin/Python source cannot be inferred reliably from DEX or native machine code alone.",
    ])
    write_report(report, str(destination / "recovery-report.json"))
    readme = (
        "# APK recovery bundle\n\n"
        f"- Input SHA-256: {report['input']['sha256']}\n"
        f"- APK format confirmed: {report['format'] == 'android-apk'}\n"
        f"- Extracted files: {len(extracted)}\n"
        "- Original source recovered: NO\n"
        "- Buildable project reconstructed: NO\n\n"
        "Packaged assets, resources and compiled components are preserved under recovered/.\n"
        "DEX files are compiled bytecode, not original source. The manifest summary decodes selected\n"
        "metadata; full resource-table decoding requires dedicated tools. Review extracted files as untrusted input.\n"
    )
    (destination / "README.md").write_text(readme, encoding="utf-8")
    return report


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Inspect or safely extract an Android APK.")
    parser.add_argument("apk", help="Path to an APK file.")
    parser.add_argument("--out", help="Empty output directory for extracted recovery bundle.")
    parser.add_argument("--jadx", action="store_true", help="Opt in to external JADX decompilation when installed.")
    parser.add_argument("--apktool", action="store_true", help="Opt in to external Apktool resource decoding when installed.")
    args = parser.parse_args()
    try:
        if args.out:
            result = recover_apk(args.apk, args.out, use_jadx=args.jadx, use_apktool=args.apktool)
        else:
            if args.jadx or args.apktool:
                parser.error("--jadx and --apktool require --out")
            result = inspect_apk(args.apk)
        print(json.dumps(result, indent=2, ensure_ascii=False))
        return 0
    except (ApkInspectionError, OSError) as exc:
        parser.exit(2, f"{exc}\n")


if __name__ == "__main__":
    raise SystemExit(main())
