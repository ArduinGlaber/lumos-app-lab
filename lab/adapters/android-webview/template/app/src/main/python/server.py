"""Loopback-only Python API server for the Android WebView shell."""
import json
import sqlite3
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

_SERVER = None
_THREAD = None
_LOCK = threading.Lock()

def start_server(data_dir):
    global _SERVER, _THREAD
    with _LOCK:
        if _SERVER is not None:
            return "http://127.0.0.1:8765/"
        root = Path(__file__).resolve().parent
        db_path = Path(data_dir) / "lumos-notes.sqlite3"
        db = sqlite3.connect(db_path)
        db.execute("CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, title TEXT NOT NULL, body TEXT NOT NULL DEFAULT '')")
        db.commit()
        db.close()

        class Handler(BaseHTTPRequestHandler):
            def reply(self, value, status=200):
                payload = json.dumps(value, ensure_ascii=False).encode("utf-8")
                self.send_response(status)
                self.send_header("Content-Type", "application/json; charset=utf-8")
                self.send_header("Content-Length", str(len(payload)))
                self.end_headers()
                self.wfile.write(payload)

            def do_GET(self):
                parsed = urlparse(self.path)
                if parsed.path == "/api/notes":
                    query = parse_qs(parsed.query).get("q", [""])[0]
                    with sqlite3.connect(db_path) as conn:
                        conn.row_factory = sqlite3.Row
                        rows = conn.execute("SELECT * FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY id DESC", (f"%{query}%", f"%{query}%")).fetchall()
                    return self.reply([dict(row) for row in rows])
                relative = "index.html" if parsed.path == "/" else parsed.path.lstrip("/")
                target = (root / "web" / relative).resolve()
                web_root = (root / "web").resolve()
                if web_root not in target.parents or not target.is_file():
                    return self.send_error(404)
                body = target.read_bytes()
                kind = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8", ".js": "text/javascript; charset=utf-8"}.get(target.suffix, "application/octet-stream")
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
                if urlparse(self.path).path != "/api/notes":
                    return self.send_error(404)
                try:
                    item = self.read_body()
                    title = item.get("title", "").strip()
                    if not title:
                        raise ValueError("Title is required")
                    with sqlite3.connect(db_path) as conn:
                        cur = conn.execute("INSERT INTO notes(title,body) VALUES(?,?)", (title, item.get("body", "")))
                        note_id = cur.lastrowid
                    return self.reply({"id": note_id, "title": title, "body": item.get("body", "")}, 201)
                except (ValueError, json.JSONDecodeError) as exc:
                    return self.reply({"error": str(exc)}, 400)

            def do_PUT(self):
                import re
                match = re.fullmatch(r"/api/notes/(\d+)", urlparse(self.path).path)
                if not match:
                    return self.send_error(404)
                try:
                    item = self.read_body()
                    title = item.get("title", "").strip()
                    if not title:
                        raise ValueError("Title is required")
                    with sqlite3.connect(db_path) as conn:
                        cur = conn.execute("UPDATE notes SET title=?,body=? WHERE id=?", (title, item.get("body", ""), int(match.group(1))))
                    if not cur.rowcount:
                        return self.reply({"error": "Note not found"}, 404)
                    return self.reply({"id": int(match.group(1)), "title": title, "body": item.get("body", "")})
                except (ValueError, json.JSONDecodeError) as exc:
                    return self.reply({"error": str(exc)}, 400)

            def do_DELETE(self):
                import re
                match = re.fullmatch(r"/api/notes/(\d+)", urlparse(self.path).path)
                if not match:
                    return self.send_error(404)
                with sqlite3.connect(db_path) as conn:
                    cur = conn.execute("DELETE FROM notes WHERE id=?", (int(match.group(1)),))
                return self.reply({"deleted": bool(cur.rowcount)})

            def log_message(self, *args):
                pass

        _SERVER = ThreadingHTTPServer(("127.0.0.1", 8765), Handler)
        _THREAD = threading.Thread(target=_SERVER.serve_forever, daemon=True)
        _THREAD.start()
        deadline = time.monotonic() + 5
        while time.monotonic() < deadline:
            if _THREAD.is_alive():
                return "http://127.0.0.1:8765/"
            time.sleep(0.05)
        raise RuntimeError("Python HTTP server did not start")
