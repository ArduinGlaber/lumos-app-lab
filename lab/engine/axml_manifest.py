"""Bounded decoder for the Android binary XML manifest metadata used by APK inspection.

This is an inventory parser, not a general XML serializer. It extracts package, SDK,
requested/declared permissions and selected application flags without executing APK code.
"""
from __future__ import annotations

import struct
from typing import Any

RES_XML = 0x0003
RES_STRING_POOL = 0x0001
RES_XML_START_ELEMENT = 0x0102
MAX_STRINGS = 100_000
MAX_CHUNKS = 100_000


class BinaryXmlError(ValueError):
    """Raised when Android binary XML has invalid chunk boundaries or indexes."""


def _u16(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 2 > len(data):
        raise BinaryXmlError("Truncated 16-bit value in binary XML.")
    return struct.unpack_from("<H", data, offset)[0]


def _u32(data: bytes, offset: int) -> int:
    if offset < 0 or offset + 4 > len(data):
        raise BinaryXmlError("Truncated 32-bit value in binary XML.")
    return struct.unpack_from("<I", data, offset)[0]


def _length8(data: bytes, offset: int) -> tuple[int, int]:
    if offset >= len(data):
        raise BinaryXmlError("Truncated UTF-8 string length.")
    first = data[offset]
    if first & 0x80:
        if offset + 2 > len(data):
            raise BinaryXmlError("Truncated extended UTF-8 string length.")
        return ((first & 0x7F) << 8) | data[offset + 1], offset + 2
    return first, offset + 1


def _length16(data: bytes, offset: int) -> tuple[int, int]:
    first = _u16(data, offset)
    if first & 0x8000:
        return ((first & 0x7FFF) << 16) | _u16(data, offset + 2), offset + 4
    return first, offset + 2


def _string_pool(data: bytes, offset: int, header_size: int, chunk_size: int) -> list[str]:
    if header_size < 28 or chunk_size < header_size:
        raise BinaryXmlError("Invalid Android string-pool header.")
    count = _u32(data, offset + 8)
    flags = _u32(data, offset + 16)
    strings_start = _u32(data, offset + 20)
    if count > MAX_STRINGS or header_size + count * 4 > chunk_size:
        raise BinaryXmlError("Android string pool exceeds safe limits.")
    if strings_start >= chunk_size:
        raise BinaryXmlError("Android string pool data offset is out of bounds.")
    utf8 = bool(flags & 0x100)
    result: list[str] = []
    for index in range(count):
        relative = _u32(data, offset + header_size + index * 4)
        position = offset + strings_start + relative
        limit = offset + chunk_size
        if position < offset + strings_start or position >= limit:
            raise BinaryXmlError("Android string offset is out of bounds.")
        if utf8:
            _, position = _length8(data, position)
            byte_length, position = _length8(data, position)
            end = position + byte_length
            if end >= limit or data[end] != 0:
                raise BinaryXmlError("Invalid UTF-8 string terminator.")
            value = data[position:end].decode("utf-8", "replace")
        else:
            char_length, position = _length16(data, position)
            end = position + char_length * 2
            if end + 2 > limit or data[end:end + 2] != b"\0\0":
                raise BinaryXmlError("Invalid UTF-16 string terminator.")
            value = data[position:end].decode("utf-16le", "replace")
        result.append(value)
    return result


def _typed_value(data: bytes, offset: int, strings: list[str]) -> Any:
    value_size = _u16(data, offset + 12)
    value_type = data[offset + 15]
    value_data = _u32(data, offset + 16)
    if value_size < 8:
        raise BinaryXmlError("Invalid typed value in Android manifest.")
    if value_type == 0x03:
        if value_data >= len(strings):
            raise BinaryXmlError("String attribute index is out of bounds.")
        return strings[value_data]
    if value_type == 0x12:
        return bool(value_data)
    if value_type == 0x10:
        return value_data
    if value_type == 0x11:
        return f"0x{value_data:08x}"
    return value_data


def decode_binary_manifest(data: bytes) -> dict[str, Any]:
    """Decode useful metadata from a bounded Android binary XML manifest."""
    if len(data) < 8 or _u16(data, 0) != RES_XML:
        raise BinaryXmlError("Input is not an Android binary XML document.")
    header_size = _u16(data, 2)
    total_size = _u32(data, 4)
    if header_size < 8 or total_size > len(data) or total_size < header_size:
        raise BinaryXmlError("Invalid Android binary XML document size.")

    strings: list[str] = []
    package = None
    sdk: dict[str, Any] = {}
    requested_permissions: set[str] = set()
    declared_permissions: set[str] = set()
    application: dict[str, Any] = {}
    offset = header_size
    chunks_seen = 0
    while offset < total_size:
        chunks_seen += 1
        if chunks_seen > MAX_CHUNKS or offset + 8 > total_size:
            raise BinaryXmlError("Android binary XML chunk limit or boundary exceeded.")
        chunk_type = _u16(data, offset)
        chunk_header = _u16(data, offset + 2)
        chunk_size = _u32(data, offset + 4)
        if chunk_header < 8 or chunk_size < chunk_header or offset + chunk_size > total_size:
            raise BinaryXmlError("Invalid Android binary XML chunk boundary.")
        if chunk_type == RES_STRING_POOL:
            strings = _string_pool(data, offset, chunk_header, chunk_size)
        elif chunk_type == RES_XML_START_ELEMENT:
            if not strings or chunk_header < 16 or chunk_size < 36:
                raise BinaryXmlError("Start-element chunk has no valid string pool or header.")
            name_index = _u32(data, offset + 20)
            if name_index >= len(strings):
                raise BinaryXmlError("Element name index is out of bounds.")
            tag = strings[name_index]
            attribute_start = _u16(data, offset + 24)
            attribute_size = _u16(data, offset + 26)
            attribute_count = _u16(data, offset + 28)
            if attribute_size < 20 or attribute_count > 4096:
                raise BinaryXmlError("Invalid Android manifest attribute layout.")
            attributes_offset = offset + 16 + attribute_start
            attributes_end = attributes_offset + attribute_count * attribute_size
            if attributes_offset < offset + chunk_header or attributes_end > offset + chunk_size:
                raise BinaryXmlError("Android manifest attributes exceed their chunk.")
            attributes: dict[str, Any] = {}
            for index in range(attribute_count):
                attr_offset = attributes_offset + index * attribute_size
                name_index = _u32(data, attr_offset + 4)
                raw_index = _u32(data, attr_offset + 8)
                if name_index >= len(strings):
                    raise BinaryXmlError("Attribute name index is out of bounds.")
                if raw_index != 0xFFFFFFFF:
                    if raw_index >= len(strings):
                        raise BinaryXmlError("Raw attribute string index is out of bounds.")
                    value = strings[raw_index]
                else:
                    value = _typed_value(data, attr_offset, strings)
                attributes[strings[name_index]] = value

            if tag == "manifest":
                package = attributes.get("package", package)
            elif tag == "uses-sdk":
                for key in ("minSdkVersion", "targetSdkVersion", "maxSdkVersion"):
                    if key in attributes:
                        sdk[key] = attributes[key]
            elif tag.startswith("uses-permission"):
                name = attributes.get("name")
                if isinstance(name, str) and name:
                    requested_permissions.add(name)
            elif tag == "permission":
                name = attributes.get("name")
                if isinstance(name, str) and name:
                    declared_permissions.add(name)
            elif tag == "application":
                for key in ("debuggable", "allowBackup", "usesCleartextTraffic"):
                    if key in attributes:
                        application[key] = attributes[key]
        offset += chunk_size

    return {
        "package": package,
        "sdk": sdk,
        "requested_permissions": sorted(requested_permissions),
        "declared_permissions": sorted(declared_permissions),
        "application": application,
    }
