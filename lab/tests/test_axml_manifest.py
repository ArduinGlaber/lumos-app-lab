from __future__ import annotations

import struct
import tempfile
import unittest
import zipfile
from pathlib import Path
import sys

ENGINE = Path(__file__).resolve().parents[1] / "engine"
sys.path.insert(0, str(ENGINE))
from axml_manifest import BinaryXmlError, decode_binary_manifest
from apk_recovery import inspect_apk, recover_apk


def _length8(value: int) -> bytes:
    if value >= 0x80:
        return bytes([0x80 | (value >> 8), value & 0xFF])
    return bytes([value])


def _string_pool(values: list[str]) -> bytes:
    encoded = []
    offsets = []
    for value in values:
        raw = value.encode("utf-8")
        offsets.append(sum(len(item) for item in encoded))
        encoded.append(_length8(len(value)) + _length8(len(raw)) + raw + b"\0")
    data = b"".join(encoded)
    strings_start = 28 + 4 * len(values)
    size = strings_start + len(data)
    header = struct.pack("<HHI", 0x0001, 28, size)
    header += struct.pack("<IIIII", len(values), 0, 0x100, strings_start, 0)
    return header + b"".join(struct.pack("<I", item) for item in offsets) + data


def _start_element(tag: int, attrs: list[tuple[int, str, int | str]]) -> bytes:
    values = []
    for name_index, kind, value in attrs:
        if kind == "string":
            raw = 0xFFFFFFFF
            typed_type = 0x03
            typed_data = int(value)
        else:
            raw = 0xFFFFFFFF
            typed_type = 0x10
            typed_data = int(value)
        values.append(struct.pack("<IIIHBBI", 0xFFFFFFFF, name_index, raw, 8, 0, typed_type, typed_data))
    ext = struct.pack("<IIHHHHHH", 0xFFFFFFFF, tag, 20, 20, len(attrs), 0, 0, 0)
    node = struct.pack("<II", 1, 0xFFFFFFFF)
    payload = node + ext + b"".join(values)
    return struct.pack("<HHI", 0x0102, 16, 16 + len(payload)) + payload


def _binary_manifest() -> bytes:
    names = [
        "manifest", "package", "org.example.inventory",
        "uses-sdk", "minSdkVersion", "targetSdkVersion",
        "uses-permission", "name", "android.permission.INTERNET",
        "android.permission.CAMERA",
    ]
    index = {value: i for i, value in enumerate(names)}
    pool = _string_pool(names)
    nodes = [
        _start_element(index["manifest"], [(index["package"], "string", index["org.example.inventory"])]),
        _start_element(index["uses-sdk"], [
            (index["minSdkVersion"], "int", 24),
            (index["targetSdkVersion"], "int", 35),
        ]),
        _start_element(index["uses-permission"], [(index["name"], "string", index["android.permission.INTERNET"])]),
        _start_element(index["uses-permission"], [(index["name"], "string", index["android.permission.CAMERA"])]),
    ]
    body = pool + b"".join(nodes)
    return struct.pack("<HHI", 0x0003, 8, 8 + len(body)) + body


class BinaryManifestTests(unittest.TestCase):
    def test_decodes_package_sdk_and_requested_permissions(self):
        report = decode_binary_manifest(_binary_manifest())
        self.assertEqual(report["package"], "org.example.inventory")
        self.assertEqual(report["sdk"], {"minSdkVersion": 24, "targetSdkVersion": 35})
        self.assertEqual(report["requested_permissions"], [
            "android.permission.CAMERA",
            "android.permission.INTERNET",
        ])

    def test_rejects_truncated_binary_xml(self):
        with self.assertRaises(BinaryXmlError):
            decode_binary_manifest(b"\x03\x00\x08\x00\x40\x00\x00\x00")

    def test_apk_inspection_and_recovery_include_binary_manifest_metadata(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            apk = root / "fixture.apk"
            with zipfile.ZipFile(apk, "w") as archive:
                archive.writestr("AndroidManifest.xml", _binary_manifest())
                archive.writestr("resources.arsc", b"compiled-resource-table")
                archive.writestr("classes.dex", b"dex\n035\0sample-compiled-bytecode")
                archive.writestr("assets/index.html", "<h1>Fixture UI</h1>")
                archive.writestr("res/drawable/icon.xml", "<vector/>")
            report = inspect_apk(str(apk))
            self.assertEqual(report["manifest"]["package"], "org.example.inventory")
            self.assertIn("android.permission.INTERNET", report["manifest"]["requested_permissions"])
            output = root / "recovered"
            recovered = recover_apk(str(apk), str(output))
            self.assertEqual(recovered["extraction"]["files_extracted"], 5)
            self.assertTrue((output / "recovered/compiled_components/AndroidManifest.xml").is_file())
            self.assertTrue((output / "recovered/packaged_resources/res/drawable/icon.xml").is_file())
            self.assertFalse(recovered["recovery_assessment"]["original_source_recovered"])
            self.assertFalse(recovered["recovery_assessment"]["buildable_project_reconstructed"])


if __name__ == "__main__":
    unittest.main()
