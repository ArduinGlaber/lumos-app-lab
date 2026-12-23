#!/usr/bin/env python3
"""Serve the Lumos App Lab interface locally using only Python's standard library."""
from __future__ import annotations
import argparse
import json
import os
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

WEB_ROOT = Path(__file__).resolve().parent

class LabUIHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=str(WEB_ROOT), **kwargs)

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; connect-src 'self'; base-uri 'none'; frame-ancestors 'none'")
        super().end_headers()

    def do_GET(self):
        path = urlsplit(self.path).path
        if path == "/healthz":
            payload = json.dumps({"status": "ok", "service": "lumos-lab-ui"}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)
            return
        if path.startswith("/api/"):
            self.send_error(404, "The application API is not connected yet")
            return
        if path == "/":
            self.path = "/index.html"
        super().do_GET()

    def log_message(self, format, *args):
        if os.environ.get("LUMOS_UI_ACCESS_LOG") == "1":
            super().log_message(format, *args)

def make_server(host: str = "127.0.0.1", port: int = 8766) -> ThreadingHTTPServer:
    """Create the local UI server. The default bind is loopback-only."""
    return ThreadingHTTPServer((host, port), LabUIHandler)

def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=os.environ.get("LUMOS_UI_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("LUMOS_UI_PORT", "8766")))
    args = parser.parse_args()
    server = make_server(args.host, args.port)
    print(f"Lumos App Lab UI: http://{args.host}:{server.server_port}/", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()

if __name__ == "__main__":
    main()
