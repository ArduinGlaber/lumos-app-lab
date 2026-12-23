"""Field Notes domain API plugged into the shared Android WebView loopback host."""
from __future__ import annotations

import base64
import binascii
import re
import sqlite3
import uuid
from pathlib import Path
from typing import Any
from loopback_host import ApiResponse

PHOTO_TYPES = {
    "image/jpeg": (".jpg", lambda data: data.startswith(b"\xff\xd8\xff")),
    "image/png": (".png", lambda data: data.startswith(b"\x89PNG\r\n\x1a\n")),
    "image/webp": (".webp", lambda data: len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"),
}


def create_notes_dispatcher(data_dir: str | Path):
    """Initialize private Notes storage and return its domain-only route dispatcher."""
    data_root = Path(data_dir)
    data_root.mkdir(parents=True, exist_ok=True)
    database = data_root / "lumos-notes.sqlite3"
    photo_root = data_root / "photos"
    photo_root.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(database) as connection:
        connection.execute(
            "CREATE TABLE IF NOT EXISTS notes("
            "id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '')"
        )
        connection.execute(
            "CREATE TABLE IF NOT EXISTS note_photos("
            "id INTEGER PRIMARY KEY, note_id INTEGER NOT NULL, filename TEXT NOT NULL UNIQUE,"
            "mime_type TEXT NOT NULL, size_bytes INTEGER NOT NULL,"
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )

    def connect():
        connection = sqlite3.connect(database)
        connection.row_factory = sqlite3.Row
        return connection

    def require_object(payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise ValueError("Request body must be a JSON object")
        return payload

    def list_notes(query: dict[str, list[str]]) -> list[dict[str, Any]]:
        term = query.get("q", [""])[0]
        with connect() as connection:
            rows = connection.execute(
                "SELECT * FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY id DESC",
                (f"%{term}%", f"%{term}%"),
            ).fetchall()
            result = []
            for row in rows:
                item = dict(row)
                item["photos"] = [
                    {"id": photo["id"], "mime_type": photo["mime_type"], "size_bytes": photo["size_bytes"]}
                    for photo in connection.execute(
                        "SELECT id,mime_type,size_bytes FROM note_photos WHERE note_id=? ORDER BY id",
                        (item["id"],),
                    ).fetchall()
                ]
                result.append(item)
            return result

    def save_note(payload: Any, note_id: int | None = None) -> tuple[int, dict[str, Any]]:
        item = require_object(payload)
        title = item.get("title", "")
        body = item.get("body", "")
        if not isinstance(title, str) or not title.strip():
            raise ValueError("Title is required")
        if not isinstance(body, str):
            raise ValueError("Note body must be text")
        title = title.strip()
        with connect() as connection:
            if note_id is None:
                cursor = connection.execute(
                    "INSERT INTO notes(title,body) VALUES(?,?)", (title, body)
                )
                note_id = cursor.lastrowid
                status = 201
            else:
                cursor = connection.execute(
                    "UPDATE notes SET title=?,body=? WHERE id=?", (title, body, int(note_id))
                )
                if not cursor.rowcount:
                    return 404, {"error": "Note not found"}
                status = 200
            row = connection.execute(
                "SELECT id,title,body FROM notes WHERE id=?", (int(note_id),)
            ).fetchone()
        return status, dict(row)

    def add_photo(note_id: int, payload: Any) -> tuple[int, dict[str, Any]]:
        item = require_object(payload)
        mime_type = item.get("mime_type")
        encoded = item.get("data", "")
        if mime_type not in PHOTO_TYPES or not isinstance(encoded, str):
            raise ValueError("Unsupported image type")
        try:
            image_bytes = base64.b64decode(encoded, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Invalid image data") from exc
        if not image_bytes or len(image_bytes) > 5 * 1024 * 1024:
            raise ValueError("Photo must be between 1 byte and 5 MB")
        suffix, validator = PHOTO_TYPES[mime_type]
        if not validator(image_bytes):
            raise ValueError("Image content does not match its MIME type")
        with connect() as connection:
            exists = connection.execute(
                "SELECT 1 FROM notes WHERE id=?", (int(note_id),)
            ).fetchone()
        if not exists:
            return 404, {"error": "Note not found"}

        filename = uuid.uuid4().hex + suffix
        target = photo_root / filename
        target.write_bytes(image_bytes)
        try:
            with connect() as connection:
                cursor = connection.execute(
                    "INSERT INTO note_photos(note_id,filename,mime_type,size_bytes) "
                    "VALUES(?,?,?,?)",
                    (int(note_id), filename, mime_type, len(image_bytes)),
                )
                photo_id = cursor.lastrowid
        except Exception:
            target.unlink(missing_ok=True)
            raise
        return 201, {
            "id": photo_id,
            "note_id": int(note_id),
            "mime_type": mime_type,
            "size_bytes": len(image_bytes),
        }

    def read_photo(photo_id: int):
        with connect() as connection:
            photo = connection.execute(
                "SELECT filename,mime_type FROM note_photos WHERE id=?", (int(photo_id),)
            ).fetchone()
        if photo is None:
            return 404, {"error": "Photo not found"}
        target = photo_root / photo["filename"]
        if not target.is_file():
            return 404, {"error": "Photo data missing"}
        return ApiResponse(
            200,
            target.read_bytes(),
            photo["mime_type"],
            {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff"},
        )

    def delete_photo(photo_id: int) -> dict[str, bool]:
        with connect() as connection:
            photo = connection.execute(
                "SELECT filename FROM note_photos WHERE id=?", (int(photo_id),)
            ).fetchone()
            if photo is None:
                return {"deleted": False}
            connection.execute("DELETE FROM note_photos WHERE id=?", (int(photo_id),))
        (photo_root / photo["filename"]).unlink(missing_ok=True)
        return {"deleted": True}

    def delete_note(note_id: int) -> dict[str, bool]:
        with connect() as connection:
            photos = connection.execute(
                "SELECT filename FROM note_photos WHERE note_id=?", (int(note_id),)
            ).fetchall()
            cursor = connection.execute("DELETE FROM notes WHERE id=?", (int(note_id),))
            if cursor.rowcount:
                connection.execute(
                    "DELETE FROM note_photos WHERE note_id=?", (int(note_id),)
                )
        if cursor.rowcount:
            for photo in photos:
                (photo_root / photo["filename"]).unlink(missing_ok=True)
        return {"deleted": bool(cursor.rowcount)}

    def dispatch(method: str, path: str, query: dict[str, list[str]], payload: Any):
        if method == "GET" and path == "/api/notes":
            return 200, list_notes(query)
        if method == "GET":
            match = re.fullmatch(r"/api/photos/([0-9]+)", path)
            if match:
                return read_photo(int(match.group(1)))
        if method == "POST":
            if path == "/api/notes":
                return save_note(payload)
            match = re.fullmatch(r"/api/notes/([0-9]+)/photos", path)
            if match:
                return add_photo(int(match.group(1)), payload)
        if method == "PUT":
            match = re.fullmatch(r"/api/notes/([0-9]+)", path)
            if match:
                return save_note(payload, int(match.group(1)))
        if method == "DELETE":
            match = re.fullmatch(r"/api/photos/([0-9]+)", path)
            if match:
                return 200, delete_photo(int(match.group(1)))
            match = re.fullmatch(r"/api/notes/([0-9]+)", path)
            if match:
                return 200, delete_note(int(match.group(1)))
        return 404, {"error": "Not found"}

    return dispatch
