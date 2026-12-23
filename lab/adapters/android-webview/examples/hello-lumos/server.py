"""Hello app API composition: domain routes plug into the shared loopback host."""
from pathlib import Path
from loopback_host import start_server as start_host, stop_server as stop_host


def dispatch(method, path, query, payload):
    if method == "GET" and path == "/api/health":
        return 200, {"ok": True, "app": "hello-lumos", "message": "Independent app host is running"}
    if method == "POST" and path == "/api/echo":
        if not isinstance(payload, dict):
            raise ValueError("A JSON object is required")
        return 201, {"received": payload}
    return 404, {"error": "Route not found"}


def start_server(data_dir, auth_token):
    web_dir = Path(__file__).resolve().parent / "web"
    return start_host(data_dir, auth_token, web_dir, dispatch)


def stop_server(expected_token):
    return stop_host(expected_token)
