#!/usr/bin/env python3
"""Generate a domain-neutral Python + HTML/CSS/JS + SQLite web starter."""
from __future__ import annotations

import argparse
import html
import json
import mimetypes
import os
from pathlib import Path
from typing import Any
from urllib.parse import unquote, urlsplit

from validate_project import validate

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "PROJECT_SPEC.schema.json"
GENERATOR_VERSION = 1


def _require_supported_target(project: dict[str, Any]) -> None:
    target = project["target"]
    expected = {
        "platform": "web",
        "application_type": "web",
        "frontend": "html-css-js",
        "backend": "python",
    }
    mismatches = [
        f"{key} must be {value!r} (got {target.get(key)!r})"
        for key, value in expected.items()
        if target.get(key) != value
    ]
    if target.get("stack") not in {"auto", "python-web"}:
        mismatches.append("stack must resolve to python-web (got " + repr(target.get("stack")) + ")")
    if mismatches:
        raise ValueError("The Python web starter does not support this contract: " + "; ".join(mismatches))


def _server_source(project: dict[str, Any]) -> str:
    project_json = repr(json.dumps(project, ensure_ascii=False, separators=(",", ":")))
    template = '''"""Generated standard-library web application with SQLite persistence."""
from __future__ import annotations

import json
import mimetypes
import os
import sqlite3
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import unquote, urlsplit

PROJECT = json.loads(__PROJECT_JSON__)
ROOT = Path(__file__).resolve().parent
WEB_ROOT = (ROOT / "web").resolve()
DATA_ROOT = Path(os.environ.get("LUMOS_DATA_DIR", ROOT / "data")).expanduser().resolve()
DATABASE = DATA_ROOT / "app.sqlite3"
MAX_BODY_BYTES = 1_000_000


def connect():
    DATA_ROOT.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE)
    connection.row_factory = sqlite3.Row
    connection.execute("""
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            payload_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    connection.commit()
    return connection


class Handler(BaseHTTPRequestHandler):
    def send_json(self, status, payload):
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = unquote(urlsplit(self.path).path)
        if path == "/api/health":
            return self.send_json(200, {
                "ok": True,
                "app": PROJECT["project"]["id"],
                "message": "Python web application is running",
            })
        if path == "/api/project":
            return self.send_json(200, {
                "project": PROJECT["project"],
                "target": PROJECT["target"],
                "requirements": PROJECT["requirements"],
                "acceptance": PROJECT["acceptance"],
            })
        if path == "/api/records":
            connection = connect()
            try:
                rows = connection.execute(
                    "SELECT id, payload_json, created_at FROM records ORDER BY id DESC LIMIT 100"
                ).fetchall()
            finally:
                connection.close()
            return self.send_json(200, [{
                "id": row["id"],
                "payload": json.loads(row["payload_json"]),
                "created_at": row["created_at"],
            } for row in rows])
        return self.serve_static(path)

    def do_POST(self):
        path = unquote(urlsplit(self.path).path)
        if path != "/api/records":
            return self.send_json(404, {"error": "Route not found"})
        try:
            size = int(self.headers.get("Content-Length", "0"))
        except ValueError:
            return self.send_json(400, {"error": "Invalid Content-Length"})
        if size < 1 or size > MAX_BODY_BYTES:
            return self.send_json(413, {"error": "Request body must be between 1 byte and 1 MB"})
        try:
            payload = json.loads(self.rfile.read(size).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return self.send_json(400, {"error": "A valid JSON object is required"})
        if not isinstance(payload, dict):
            return self.send_json(400, {"error": "A JSON object is required"})
        created_at = datetime.now(timezone.utc).isoformat()
        connection = connect()
        try:
            cursor = connection.execute(
                "INSERT INTO records (payload_json, created_at) VALUES (?, ?)",
                (json.dumps(payload, ensure_ascii=False), created_at),
            )
            record_id = cursor.lastrowid
            connection.commit()
        finally:
            connection.close()
        return self.send_json(201, {"id": record_id, "payload": payload, "created_at": created_at})

    def serve_static(self, request_path):
        relative = "index.html" if request_path in {"", "/"} else request_path.lstrip("/")
        candidate = (WEB_ROOT / relative).resolve()
        try:
            candidate.relative_to(WEB_ROOT)
        except ValueError:
            return self.send_json(404, {"error": "File not found"})
        if not candidate.is_file():
            return self.send_json(404, {"error": "File not found"})
        body = candidate.read_bytes()
        content_type = mimetypes.guess_type(candidate.name)[0] or "application/octet-stream"
        if content_type.startswith("text/") or content_type in {"application/javascript", "application/json"}:
            content_type += "; charset=utf-8"
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format, *args):
        print("%s - %s" % (self.address_string(), format % args))


def main():
    port = int(os.environ.get("PORT", "8000"))
    connection = connect()
    connection.close()
    server = ThreadingHTTPServer(("127.0.0.1", port), Handler)
    print(f"{PROJECT['project']['name']} available at http://127.0.0.1:{port}")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
'''
    return template.replace("__PROJECT_JSON__", project_json)


def _html_source(project: dict[str, Any]) -> str:
    name = html.escape(project["project"]["name"])
    description = html.escape(project["project"].get("description", "A new application scaffold."))
    goal = html.escape(project["brief"]["user_goal"])
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <meta name="description" content="{description}">
  <title>{name}</title>
  <link rel="stylesheet" href="/style.css">
  <script src="/app.js" defer></script>
</head>
<body>
  <main>
    <header>
      <p class="eyebrow">LUMOS GENERATED WEB STARTER</p>
      <h1>{name}</h1>
      <p>{description}</p>
    </header>
    <section class="panel">
      <h2>Project goal</h2>
      <p>{goal}</p>
      <p id="health" role="status">Checking local application server…</p>
    </section>
    <section class="panel">
      <h2>Generic record store</h2>
      <p>This neutral storage example is a starting point, not your application's finished business workflow.</p>
      <form id="record-form">
        <label for="record-value">Record text</label>
        <input id="record-value" maxlength="500" required>
        <button type="submit">Save record</button>
      </form>
      <ul id="records" aria-live="polite"></ul>
    </section>
  </main>
</body>
</html>
'''


def _css_source() -> str:
    return '''*{box-sizing:border-box}body{margin:0;background:#f3f5fa;color:#172033;font:16px/1.55 system-ui,sans-serif}main{width:min(760px,calc(100% - 32px));margin:48px auto}.eyebrow{font-size:12px;font-weight:800;letter-spacing:.14em;color:#6251a4}h1{font-size:clamp(30px,6vw,48px);line-height:1.1;margin:8px 0}h2{margin-top:0}.panel{background:white;border:1px solid #dfe4ef;border-radius:16px;padding:22px;margin-top:18px;box-shadow:0 8px 24px #18233a0b}#health{color:#3b6b4c}form{display:grid;gap:10px;max-width:420px}input{padding:12px;border:1px solid #b9c3d6;border-radius:9px;font:inherit}button{justify-self:start;padding:11px 16px;border:0;border-radius:9px;background:#50418b;color:white;font:inherit;font-weight:700;cursor:pointer}li{margin:8px 0;overflow-wrap:anywhere}
'''


def _js_source() -> str:
    return '''const health=document.querySelector("#health");
const records=document.querySelector("#records");
const form=document.querySelector("#record-form");
const input=document.querySelector("#record-value");

async function loadRecords(){
  const response=await fetch("/api/records");
  if(!response.ok)throw new Error("Could not load records");
  const items=await response.json();
  records.replaceChildren();
  items.forEach(item=>{
    const li=document.createElement("li");
    li.textContent=JSON.stringify(item.payload);
    records.append(li);
  });
}
async function start(){
  try{
    const response=await fetch("/api/health");
    const result=await response.json();
    if(!response.ok)throw new Error("Server unavailable");
    health.textContent=result.message;
    await loadRecords();
  }catch(error){health.textContent=error.message;}
}
form.addEventListener("submit",async event=>{
  event.preventDefault();
  const value=input.value.trim();
  if(!value)return;
  const response=await fetch("/api/records",{
    method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify({label:value})
  });
  if(!response.ok){health.textContent="Could not save record";return;}
  input.value="";
  await loadRecords();
});
void start();
'''


def generate(project_path: Path, output_dir: Path) -> dict[str, Any]:
    project = validate(project_path, SCHEMA)
    _require_supported_target(project)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Refusing to generate into a non-empty directory: {output_dir}")
    output_dir.mkdir(parents=True, exist_ok=True)
    web_dir = output_dir / "web"
    web_dir.mkdir(exist_ok=True)
    files = {
        "server.py": _server_source(project),
        "web/index.html": _html_source(project),
        "web/style.css": _css_source(),
        "web/app.js": _js_source(),
        "project.json": json.dumps(project, ensure_ascii=False, indent=2) + "\n",
        "README.md": (
            f"# {project['project']['name']}\n\n"
            "Generated Python web starter. Run python3 server.py; the server binds to 127.0.0.1.\n\n"
            "SQLite data is stored in data/app.sqlite3 by default. Set LUMOS_DATA_DIR to move it.\n"
            "Implement the project's domain-specific requirements before treating this scaffold as complete.\n"
        ),
        ".gitignore": "data/\n__pycache__/\n*.pyc\n.env\n",
    }
    for relative, content in files.items():
        destination = output_dir / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(content, encoding="utf-8")
    compile(files["server.py"], str(output_dir / "server.py"), "exec")
    report = {
        "generator_version": GENERATOR_VERSION,
        "adapter_id": "python-web-starter",
        "status": "starter_scaffold_generated",
        "project_id": project["project"]["id"],
        "generated_files": sorted(files),
        "not_implemented": [
            "domain-specific business workflows",
            "authentication and authorization",
            "production deployment and TLS termination",
            "automated domain-specific tests",
        ],
    }
    (output_dir / "generation-report.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path, help="Path to a Lumos project contract JSON file")
    parser.add_argument("--out", type=Path, required=True, help="Output directory")
    args = parser.parse_args()
    report = generate(args.project, args.out)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
