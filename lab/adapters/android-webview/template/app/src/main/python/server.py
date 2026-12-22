"""Loopback-only Python API server for the Android WebView shell.

The UI assets are public on loopback; every /api/* route requires a per-session
Bearer token supplied by the trusted Android Activity.
"""
import hmac
import json
import sqlite3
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
    db_path = Path(data_dir) / "lumos-notes.sqlite3"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    with sqlite3.connect(db_path) as db:
        db.execute(
            "CREATE TABLE IF NOT EXISTS notes("
            "id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '')"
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
                if parsed.path != "/api/notes":
                    return self.send_error(404)
                query = parse_qs(parsed.query).get("q", [""])[0]
                with sqlite3.connect(db_path) as conn:
                    conn.row_factory = sqlite3.Row
                    rows = conn.execute(
                        "SELECT * FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY id DESC",
                        (f"%{query}%", f"%{query}%"),
                    ).fetchall()
                return self.reply([dict(row) for row in rows])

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
            if size > 1_000_000:
                raise ValueError("Request too large")
            return json.loads(self.rfile.read(size) or b"{}")

        def do_POST(self):
            if not self.require_api_auth():
                return
            if urlparse(self.path).path != "/api/notes":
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
            import re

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
            import re

            match = re.fullmatch(r"/api/notes/([0-9]+)", urlparse(self.path).path)
            if not match:
                return self.send_error(404)
            with sqlite3.connect(db_path) as conn:
                cur = conn.execute(
                    "DELETE FROM notes WHERE id=?", (int(match.group(1)),)
                )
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
