"""Loopback-only Python API server for the Android WebView shell.

The UI assets are public on loopback; every /api/* route requires a per-session
Bearer token supplied by the trusted Android Activity.
"""
import base64
import binascii
import hmac
import json
import re
import sqlite3
import uuid
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

_SERVER = None
_THREAD = None
_AUTH_STATE = None
_LOCK = threading.Lock()


def create_handler(data_dir, auth_state, web_dir=None):
    web_root_path = Path(web_dir) if web_dir is not None else Path(__file__).resolve().parent / "web"
    data_root = Path(data_dir)
    db_path = data_root / "lumos-notes.sqlite3"
    photo_root = data_root / "photos"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    photo_root.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS notes("
            "id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '')"
        )
        db.execute(
            "CREATE TABLE IF NOT EXISTS note_photos("
            "id INTEGER PRIMARY KEY, note_id INTEGER NOT NULL, filename TEXT NOT NULL UNIQUE,"
            "mime_type TEXT NOT NULL, size_bytes INTEGER NOT NULL,"
            "created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)"
        )

    class Handler(BaseHTTPRequestHandler):
        def reply(self, value, status=200, extra_headers=None):
            payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.send_header("Cache-Control", "no-store")
            if extra_headers:
                for name, value in extra_headers.items():
                    self.send_header(name, value)
            self.end_headers()
            self.wfile.write(payload)

        def authorized(self):
            expected = "Bearer " + auth_state["token"]
            supplied = self.headers.get("Authorization", "")
            return hmac.compare_digest(supplied, expected)

        def require_api_auth(self):
            if not self.path.startswith("/api/"):
                self.send_error(404)
                return False
            if not self.authorized():
                self.reply(
                    {"error": "Unauthorized"},
                    401,
                    {
                        "WWW-Authenticate": "Bearer",
                        "Cache-Control": "no-store",
                    },
                )
                return False
            return True

        def do_GET(self):
            parsed = urlparse(self.path)
            if parsed.path.startswith("/api/"):
                if not self.require_api_auth():
                    return
                photo_match = re.fullmatch(r"/api/photos/([0-9]+)", parsed.path)
                if photo_match:
                    with sqlite3.connect(db_path) as conn:
                        photo = conn.execute(
                            "SELECT filename,mime_type,size_bytes FROM note_photos WHERE id=?",
                            (int(photo_match.group(1)),),
                        ).fetchone()
                    if photo is None:
                        return self.reply({"error": "Photo not found"}, 404)
                    target = photo_root / photo[0]
                    if not target.is_file():
                        return self.reply({"error": "Photo data missing"}, 404)
                    body = target.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", photo[1])
                    self.send_header("Content-Length", str(len(body)))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("X-Content-Type-Options", "nosniff")
                    self.end_headers()
                    self.wfile.write(body)
                    return
                if parsed.path != "/api/notes":
                    return self.send_error(404)
                query = parse_qs(parsed.query).get("q", [""])[0]
                with sqlite3.connect(db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    rows = conn.execute(
                        "SELECT * FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY id DESC",
                        (f"%{query}%", f"%{query}%"),
                    ).fetchall()
                    result = []
                    for row in rows:
                        item = dict(row)
                        item["photos"] = [
                            {"id": photo[0], "mime_type": photo[1], "size_bytes": photo[2]}
                            for photo in conn.execute(
                                "SELECT id,mime_type,size_bytes FROM note_photos "
                                "WHERE note_id=? ORDER BY id",
                                (item["id"],),
                            ).fetchall()
                        ]
                        result.append(item)
                return self.reply(result)

            relative = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
            target = (web_root_path / relative).resolve()
            if web_root_path.resolve() not in target.parents or not target.is_file():
                return self.send_error(404)
            body = target.read_bytes()
            kind = {
                ".html": "text/html; charset=utf-8",
                ".css": "text/css; charset=utf-8",
                ".js": "text/javascript; charset=utf-8",
            }.get(target.suffix, "application/octet-stream")
            self.send_response(200)
            self.send_header("Content-Type", kind)
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def read_body(self):
            size = int(self.headers.get("Content-Length", "0"))
            if size < 0 or size > 8_000_000:
                raise ValueError("Request too large")
            return json.loads(self.rfile.read(size) or b"{}")

        def do_POST(self):
            if not self.require_api_auth():
                return
            path = urlparse(self.path).path
            photo_match = re.fullmatch(r"/api/notes/([0-9]+)/photos", path)
            if photo_match:
                try:
                    item = self.read_body()
                    mime_type = item.get("mime_type")
                    encoded = item.get("data", "")
                    allowed = {
                        "image/jpeg": (".jpg", lambda b: b.startswith(b"\\xff\\xd8\\xff")),
                        "image/png": (".png", lambda b: b.startswith(b"\\x89PNG\\r\\n\\x1a\\n")),
                        "image/webp": (".webp", lambda b: len(b) >= 12 and b[:4] == b"RIFF" and b[8:12] == b"WEBP"),
                    }
                    if mime_type not in allowed or not isinstance(encoded, str):
                        raise ValueError("Unsupported image type")
                    try:
                        image_bytes = base64.b64decode(encoded, validate=True)
                    except (binascii.Error, ValueError) as exc:
                        raise ValueError("Invalid image data") from exc
                    if not image_bytes or len(image_bytes) > 5 * 1024 * 1024:
                        raise ValueError("Photo must be between 1 byte and 5 MB")
                    suffix, validator = allowed[mime_type]
                    if not validator(image_bytes):
                        raise ValueError("Image content does not match its MIME type")
                    note_id = int(photo_match.group(1))
                    with sqlite3.connect(db_path) as conn:
                        exists = conn.execute(
                            "SELECT 1 FROM notes WHERE id=?", (note_id,)
                        ).fetchone()
                    if not exists:
                        return self.reply({"error": "Note not found"}, 404)
                    filename = uuid.uuid4().hex + suffix
                    target = photo_root / filename
                    target.write_bytes(image_bytes)
                    try:
                        with sqlite3.connect(db_path) as conn:
                            cur = conn.execute(
                                "INSERT INTO note_photos(note_id,filename,mime_type,size_bytes) "
                                "VALUES(?,?,?,?)",
                                (note_id, filename, mime_type, len(image_bytes)),
                            )
                            photo_id = cur.lastrowid
                    except Exception:
                        target.unlink(missing_ok=True)
                        raise
                    return self.reply(
                        {"id": photo_id, "note_id": note_id, "mime_type": mime_type,
                         "size_bytes": len(image_bytes)}, 201
                    )
                except (ValueError, json.JSONDecodeError) as exc:
                    return self.reply({"error": str(exc)}, 400)
            if path != "/api/notes":
                return self.send_error(404)
            try:
                item = self.read_body()
                title = item.get("title", "").strip()
                if not title:
                    raise ValueError("Title is required")
                with sqlite3.connect(db_path) as conn:
                    cur = conn.execute(
                        "INSERT INTO notes(title,body) VALUES(?,?)",
                        (title, item.get("body", "")),
                    )
                    note_id = cur.lastrowid
                return self.reply(
                    {"id": note_id, "title": title, "body": item.get("body", "")},
                    201,
                )
            except (ValueError, json.JSONDecodeError) as exc:
                return self.reply({"error": str(exc)}, 400)

        def do_PUT(self):
            if not self.require_api_auth():
                return
            match = re.fullmatch(r"/api/notes/([0-9]+)", urlparse(self.path).path)
            if not match:
                return self.send_error(404)
            try:
                item = self.read_body()
                title = item.get("title", "").strip()
                if not title:
                    raise ValueError("Title is required")
                with sqlite3.connect(db_path) as conn:
                    cur = conn.execute(
                        "UPDATE notes SET title=?,body=? WHERE id=?",
                        (title, item.get("body", ""), int(match.group(1))),
                    )
                if not cur.rowcount:
                    return self.reply({"error": "Note not found"}, 404)
                return self.reply(
                    {
                        "id": int(match.group(1)),
                        "title": title,
                        "body": item.get("body", ""),
                    }
                )
            except (ValueError, json.JSONDecodeError) as exc:
                return self.reply({"error": str(exc)}, 400)

        def do_DELETE(self):
            if not self.require_api_auth():
                return
            path = urlparse(self.path).path
            photo_match = re.fullmatch(r"/api/photos/([0-9]+)", path)
            if photo_match:
                with sqlite3.connect(db_path) as conn:
                    photo = conn.execute(
                        "SELECT filename FROM note_photos WHERE id=?",
                        (int(photo_match.group(1)),),
                    ).fetchone()
                    if photo is None:
                        return self.reply({"deleted": False})
                    conn.execute(
                        "DELETE FROM note_photos WHERE id=?", (int(photo_match.group(1)),)
                    )
                (photo_root / photo[0]).unlink(missing_ok=True)
                return self.reply({"deleted": True})
            match = re.fullmatch(r"/api/notes/([0-9]+)", path)
            if not match:
                return self.send_error(404)
            note_id = int(match.group(1))
            with sqlite3.connect(db_path) as conn:
                photos = conn.execute(
                    "SELECT filename FROM note_photos WHERE note_id=?", (note_id,)
                ).fetchall()
                cur = conn.execute("DELETE FROM notes WHERE id=?", (note_id,))
                if cur.rowcount:
                    conn.execute("DELETE FROM note_photos WHERE note_id=?", (note_id,))
            if cur.rowcount:
                for photo in photos:
                    (photo_root / photo[0]).unlink(missing_ok=True)
            return self.reply({"deleted": bool(cur.rowcount)})

        def log_message(self, *args):
            pass

    return Handler


class _ReadyThreadingHTTPServer(ThreadingHTTPServer):
    """Expose a startup barrier so shutdown cannot race serve_forever startup."""

    def __init__(self, *args, **kwargs):
        self.ready = threading.Event()
        super().__init__(*args, **kwargs)

    def serve_forever(self, poll_interval=0.5):
        # Mark the BaseServer shutdown event before releasing the startup barrier.
        # If shutdown races the call to super(), its request remains set and the
        # loop exits immediately after entering serve_forever.
        self._BaseServer__is_shut_down.clear()
        self.ready.set()
        return super().serve_forever(poll_interval)


def start_server(data_dir, auth_token):
    """Start the loopback API or rotate the active Activity session token."""
    global _SERVER, _THREAD, _AUTH_STATE
    if not isinstance(auth_token, str) or len(auth_token) != 64:
        raise ValueError("A 256-bit hexadecimal session token is required")

    with _LOCK:
        if _SERVER is not None and _THREAD is not None and _THREAD.is_alive():
            _AUTH_STATE["token"] = auth_token
            return "http://127.0.0.1:8765/"

        if _SERVER is not None:
            _SERVER.server_close()
            _SERVER = None
            _THREAD = None
            _AUTH_STATE = None

        auth_state = {"token": auth_token}
        server = _ReadyThreadingHTTPServer(
            ("127.0.0.1", 8765), create_handler(data_dir, auth_state)
        )
        # Wait for request threads to finish during server_close().
        server.daemon_threads = False
        _SERVER = server
        _AUTH_STATE = auth_state
        _THREAD = threading.Thread(
            target=server.serve_forever,
            name="LumosLoopbackHTTP",
            daemon=True,
        )
        _THREAD.start()

        if not server.ready.wait(5):
            auth_state["token"] = ""
            server.server_close()
            _SERVER = None
            _THREAD = None
            _AUTH_STATE = None
            raise RuntimeError("Python HTTP server did not become ready")
        return "http://127.0.0.1:8765/"


def stop_server(expected_token):
    """Invalidate and stop the server only if the caller owns its active session.

    Returns True when this call stopped the server, and False when it was already
    stopped or the supplied Activity token no longer owns the active session.
    """
    global _SERVER, _THREAD, _AUTH_STATE
    if not isinstance(expected_token, str) or len(expected_token) != 64:
        return False

    with _LOCK:
        if _SERVER is None or _THREAD is None or _AUTH_STATE is None:
            return False
        if not hmac.compare_digest(_AUTH_STATE.get("token", ""), expected_token):
            return False

        server = _SERVER
        thread = _THREAD
        # Revoke credentials before stopping the listener so in-flight/new API
        # requests fail closed as soon as shutdown begins.
        _AUTH_STATE["token"] = ""

        try:
            server.shutdown()
        finally:
            server.server_close()
            if thread is not threading.current_thread():
                thread.join(timeout=5)

            _SERVER = None
            _THREAD = None
            _AUTH_STATE = None

        if thread.is_alive():
            raise RuntimeError("Python HTTP server thread did not stop")
        return True
