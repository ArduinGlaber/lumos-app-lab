"""Domain-neutral authenticated HTTP host for Android WebView applications.

The host owns loopback binding, bearer authentication and static web delivery.
Each application supplies only its API dispatcher; domain models and storage stay
outside this module.
"""
from __future__ import annotations

import hmac
import json
import mimetypes
import threading
from dataclasses import dataclass
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse
from typing import Any, Callable

MAX_REQUEST_BYTES = 8_000_000
HOST = "127.0.0.1"
PORT = 8765

ApiDispatcher = Callable[[str, str, dict[str, list[str]], Any], "ApiResponse | tuple[int, Any]"]


@dataclass(frozen=True)
class ApiResponse:
    status: int
    body: bytes
    content_type: str = "application/json; charset=utf-8"
    headers: dict[str, str] | None = None


def _json_response(status: int, value: Any) -> ApiResponse:
    return ApiResponse(
        status=status,
        body=json.dumps(value, ensure_ascii=False).encode("utf-8"),
    )


def create_handler(
    web_dir: str | Path,
    auth_state: dict[str, str],
    api_dispatcher: ApiDispatcher,
):
    """Create an HTTP handler bound to one app's web directory and API dispatcher."""
    web_root = Path(web_dir).resolve()

    class Handler(BaseHTTPRequestHandler):
        def _send(self, response: ApiResponse) -> None:
            self.send_response(response.status)
            self.send_header("Content-Type", response.content_type)
            self.send_header("Content-Length", str(len(response.body)))
            response_headers = response.headers or {}
            if not any(name.lower() == "cache-control" for name in response_headers):
                self.send_header("Cache-Control", "no-store")
            if not any(name.lower() == "x-content-type-options" for name in response_headers):
                self.send_header("X-Content-Type-Options", "nosniff")
            for name, value in response_headers.items():
                self.send_header(name, value)
            self.end_headers()
            self.wfile.write(response.body)

        def _authorized(self) -> bool:
            supplied = self.headers.get("Authorization", "")
            expected = "Bearer " + auth_state.get("token", "")
            return bool(auth_state.get("token")) and hmac.compare_digest(supplied, expected)

        def _read_json(self) -> Any:
            raw_length = self.headers.get("Content-Length", "0")
            try:
                length = int(raw_length)
            except ValueError as exc:
                raise ValueError("Invalid Content-Length") from exc
            if length < 0 or length > MAX_REQUEST_BYTES:
                raise ValueError("Request too large")
            raw = self.rfile.read(length) if length else b"{}"
            try:
                return json.loads(raw.decode("utf-8"))
            except (UnicodeDecodeError, json.JSONDecodeError) as exc:
                raise ValueError("Request body must be valid UTF-8 JSON") from exc

        def _dispatch_api(self, method: str) -> None:
            if not self._authorized():
                unauthorized = _json_response(401, {"error": "Unauthorized"})
                self._send(ApiResponse(
                    unauthorized.status,
                    unauthorized.body,
                    unauthorized.content_type,
                    {"WWW-Authenticate": "Bearer"},
                ))
                return
            parsed = urlparse(self.path)
            try:
                payload = self._read_json() if method in {"POST", "PUT", "PATCH", "DELETE"} else None
                result = api_dispatcher(method, parsed.path, parse_qs(parsed.query), payload)
                if isinstance(result, ApiResponse):
                    self._send(result)
                    return
                status, value = result
                self._send(_json_response(status, value))
            except ValueError as exc:
                self._send(_json_response(400, {"error": str(exc)}))
            except Exception:
                # Keep internal exception details out of app-facing responses.
                self._send(_json_response(500, {"error": "Internal server error"}))

        def _serve_static(self) -> None:
            parsed = urlparse(self.path)
            relative = "index.html" if parsed.path in {"", "/"} else parsed.path.lstrip("/")
            target = (web_root / relative).resolve()
            if target != web_root and web_root not in target.parents:
                self.send_error(404)
                return
            if not target.is_file():
                self.send_error(404)
                return
            body = target.read_bytes()
            content_type, _ = mimetypes.guess_type(target.name)
            if content_type is None:
                content_type = "application/octet-stream"
            if content_type.startswith("text/") or content_type in {
                "application/javascript", "application/json"
            }:
                content_type += "; charset=utf-8"
            self._send(ApiResponse(200, body, content_type, {"Cache-Control": "no-cache"}))

        def do_GET(self):
            if urlparse(self.path).path.startswith("/api/"):
                self._dispatch_api("GET")
            else:
                self._serve_static()

        def do_POST(self):
            self._dispatch_api("POST")

        def do_PUT(self):
            self._dispatch_api("PUT")

        def do_PATCH(self):
            self._dispatch_api("PATCH")

        def do_DELETE(self):
            self._dispatch_api("DELETE")

        def log_message(self, *_args):
            # Do not log Authorization headers, request bodies or personal data.
            pass

    return Handler


class _ReadyServer(ThreadingHTTPServer):
    def __init__(self, *args, **kwargs):
        self.ready = threading.Event()
        super().__init__(*args, **kwargs)

    def serve_forever(self, poll_interval=0.5):
        self._BaseServer__is_shut_down.clear()
        self.ready.set()
        return super().serve_forever(poll_interval)


_SERVER = None
_THREAD = None
_AUTH_STATE = None
_LOCK = threading.Lock()


def start_server(data_dir: str | Path, auth_token: str, web_dir: str | Path,
                 api_dispatcher: ApiDispatcher) -> str:
    """Start the app-owned loopback host or rotate its current Activity token."""
    global _SERVER, _THREAD, _AUTH_STATE
    if not isinstance(auth_token, str) or len(auth_token) != 64:
        raise ValueError("A 256-bit hexadecimal session token is required")
    Path(data_dir).mkdir(parents=True, exist_ok=True)
    Path(web_dir).mkdir(parents=True, exist_ok=True)

    with _LOCK:
        if _SERVER is not None and _THREAD is not None and _THREAD.is_alive():
            _AUTH_STATE["token"] = auth_token
            return f"http://{HOST}:{PORT}/"
        if _SERVER is not None:
            _SERVER.server_close()
            _SERVER = _THREAD = _AUTH_STATE = None

        auth_state = {"token": auth_token}
        server = _ReadyServer(
            (HOST, PORT),
            create_handler(web_dir, auth_state, api_dispatcher),
        )
        server.daemon_threads = False
        thread = threading.Thread(
            target=server.serve_forever,
            name="LumosGenericLoopbackHTTP",
            daemon=True,
        )
        _SERVER, _THREAD, _AUTH_STATE = server, thread, auth_state
        thread.start()
        if not server.ready.wait(5):
            auth_state["token"] = ""
            server.server_close()
            _SERVER = _THREAD = _AUTH_STATE = None
            raise RuntimeError("Generic loopback HTTP host did not become ready")
        return f"http://{HOST}:{PORT}/"


def stop_server(expected_token: str) -> bool:
    """Stop only the host session owned by the supplied Activity token."""
    global _SERVER, _THREAD, _AUTH_STATE
    if not isinstance(expected_token, str) or len(expected_token) != 64:
        return False
    with _LOCK:
        if _SERVER is None or _THREAD is None or _AUTH_STATE is None:
            return False
        if not hmac.compare_digest(_AUTH_STATE.get("token", ""), expected_token):
            return False
        server, thread = _SERVER, _THREAD
        _AUTH_STATE["token"] = ""
        try:
            server.shutdown()
        finally:
            server.server_close()
            if thread is not threading.current_thread():
                thread.join(timeout=5)
            _SERVER = _THREAD = _AUTH_STATE = None
        if thread.is_alive():
            raise RuntimeError("Generic loopback HTTP host thread did not stop")
        return True
