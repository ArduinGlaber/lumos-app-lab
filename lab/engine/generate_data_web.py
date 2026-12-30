"""Generate a domain-neutral, data-model-driven Python/SQLite CRUD web application."""
from __future__ import annotations

import argparse
import html
import json
import re
from pathlib import Path
from typing import Any

try:
    from . import design as design_module
    from .validate_project import validate
except ImportError:
    import design as design_module  # type: ignore[no-redef]
    from validate_project import validate  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "PROJECT_SPEC.schema.json"
IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
SQL_TYPES = {"text": "TEXT", "long_text": "TEXT", "integer": "INTEGER",
             "number": "REAL", "boolean": "INTEGER", "date": "TEXT", "email": "TEXT"}


def validate_model(model: dict[str, Any]) -> dict[str, Any]:
    entities = model.get("entities")
    if not isinstance(entities, list) or not entities:
        raise ValueError("data_model.entities must contain at least one entity.")
    seen_entities: set[str] = set()
    for entity in entities:
        entity_id = entity.get("id", "")
        if not IDENTIFIER.fullmatch(entity_id) or entity_id in seen_entities:
            raise ValueError(f"Invalid or duplicate entity identifier: {entity_id!r}")
        seen_entities.add(entity_id)
        seen_fields: set[str] = set()
        for field in entity.get("fields", []):
            field_id = field.get("id", "")
            if not IDENTIFIER.fullmatch(field_id) or field_id in seen_fields:
                raise ValueError(f"Invalid or duplicate field identifier: {field_id!r}")
            if field.get("type") not in SQL_TYPES:
                raise ValueError(f"Unsupported field type for {entity_id}.{field_id}")
            seen_fields.add(field_id)
    return model


def _server_source(project: dict[str, Any]) -> str:
    model_json = json.dumps(project["data_model"], ensure_ascii=False, separators=(",", ":"))
    return '''"""Generated data-model-driven CRUD API; uses only Python standard library."""
from __future__ import annotations
import json
import re
import sqlite3
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse, parse_qs

MODEL = json.loads(''' + repr(model_json) + ''')
ROOT = Path(__file__).resolve().parent
DB_PATH = ROOT / "data" / "application.sqlite3"
IDENTIFIER = re.compile(r"^[a-z][a-z0-9_]{1,39}$")
SQL_TYPES = {"text": "TEXT", "long_text": "TEXT", "integer": "INTEGER",
             "number": "REAL", "boolean": "INTEGER", "date": "TEXT", "email": "TEXT"}


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB_PATH, timeout=10)
    db.row_factory = sqlite3.Row
    for entity in MODEL["entities"]:
        columns = ["id INTEGER PRIMARY KEY AUTOINCREMENT"]
        for field in entity["fields"]:
            columns.append(f"{field['id']} {SQL_TYPES[field['type']]}" +
                           (" NOT NULL" if field.get("required") else ""))
        db.execute(f"CREATE TABLE IF NOT EXISTS records_{entity['id']} ({', '.join(columns)})")
    return db


def normalize(entity, payload, partial=False):
    if not isinstance(payload, dict):
        raise ValueError("A JSON object is required.")
    allowed = {field["id"]: field for field in entity["fields"]}
    unknown = set(payload) - set(allowed)
    if unknown:
        raise ValueError("Unknown fields: " + ", ".join(sorted(unknown)))
    values = {}
    for key, field in allowed.items():
        if key not in payload:
            if not partial and field.get("required"):
                raise ValueError(f"{field['label']} is required.")
            continue
        value = payload[key]
        kind = field["type"]
        if value is None or value == "":
            if field.get("required"):
                raise ValueError(f"{field['label']} is required.")
            values[key] = None
            continue
        if kind in {"text", "long_text", "email", "date"}:
            if not isinstance(value, str):
                raise ValueError(f"{field['label']} must be text.")
            limit = field.get("max_length", 4000 if kind == "long_text" else 500)
            if len(value) > limit:
                raise ValueError(f"{field['label']} exceeds {limit} characters.")
            if kind == "email" and not re.fullmatch(r"[^@\\s]+@[^@\\s]+\\.[^@\\s]+", value):
                raise ValueError(f"{field['label']} must be a valid email.")
            values[key] = value
        elif kind == "integer":
            if isinstance(value, bool) or not isinstance(value, int):
                raise ValueError(f"{field['label']} must be an integer.")
            values[key] = value
        elif kind == "number":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{field['label']} must be a number.")
            values[key] = float(value)
        elif kind == "boolean":
            if not isinstance(value, bool):
                raise ValueError(f"{field['label']} must be true or false.")
            values[key] = int(value)
    return values


def dispatch(method, path, query, payload):
    parts = [part for part in path.strip("/").split("/") if part]
    if len(parts) < 2 or parts[0] != "api":
        return 404, {"error": "Not found"}
    entity = next((item for item in MODEL["entities"] if item["id"] == parts[1]), None)
    if entity is None:
        return 404, {"error": "Unknown entity"}
    table = "records_" + entity["id"]
    with closing(connect()) as db, db:
        if len(parts) == 2 and method == "GET":
            rows = db.execute(f"SELECT * FROM {table} ORDER BY id DESC").fetchall()
            q = (query.get("q") or [""])[0].strip().casefold()
            items = [dict(row) for row in rows]
            if q:
                searchable = [field["id"] for field in entity["fields"] if field.get("searchable", True) and field["type"] in {"text", "long_text", "email"}]
                items = [item for item in items if any(q in str(item.get(key) or "").casefold() for key in searchable)]
            return 200, {"items": items}
        if len(parts) == 2 and method == "POST":
            values = normalize(entity, payload)
            if not values:
                raise ValueError("At least one field is required.")
            columns = list(values)
            marks = ", ".join("?" for _ in columns)
            cursor = db.execute(f"INSERT INTO {table} ({', '.join(columns)}) VALUES ({marks})", [values[key] for key in columns])
            row = db.execute(f"SELECT * FROM {table} WHERE id=?", (cursor.lastrowid,)).fetchone()
            return 201, {"item": dict(row)}
        if len(parts) == 3:
            try:
                record_id = int(parts[2])
            except ValueError:
                return 400, {"error": "Record id must be an integer"}
            if method == "GET":
                row = db.execute(f"SELECT * FROM {table} WHERE id=?", (record_id,)).fetchone()
                return (200, {"item": dict(row)}) if row else (404, {"error": "Record not found"})
            if method == "PUT":
                values = normalize(entity, payload, partial=True)
                if not values:
                    raise ValueError("At least one field is required.")
                assignments = ", ".join(f"{key}=?" for key in values)
                cursor = db.execute(f"UPDATE {table} SET {assignments} WHERE id=?", [*values.values(), record_id])
                if not cursor.rowcount:
                    return 404, {"error": "Record not found"}
                row = db.execute(f"SELECT * FROM {table} WHERE id=?", (record_id,)).fetchone()
                return 200, {"item": dict(row)}
            if method == "DELETE":
                cursor = db.execute(f"DELETE FROM {table} WHERE id=?", (record_id,))
                return (200, {"deleted": True}) if cursor.rowcount else (404, {"error": "Record not found"})
    return 405, {"error": "Method not allowed"}


class Handler(BaseHTTPRequestHandler):
    def _send(self, status, value, content_type="application/json; charset=utf-8"):
        raw = json.dumps(value, ensure_ascii=False).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(raw)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(raw)

    def _body(self):
        length = int(self.headers.get("Content-Length", "0"))
        if length < 0 or length > 1000000:
            raise ValueError("Request body too large.")
        return json.loads(self.rfile.read(length) or b"{}")

    def _api(self, method):
        parsed = urlparse(self.path)
        try:
            payload = self._body() if method in {"POST", "PUT", "DELETE"} else None
            status, value = dispatch(method, parsed.path, parse_qs(parsed.query), payload)
            self._send(status, value)
        except (ValueError, json.JSONDecodeError) as exc:
            self._send(400, {"error": str(exc)})

    def do_GET(self):
        if urlparse(self.path).path.startswith("/api/"):
            return self._api("GET")
        relative = "index.html" if self.path == "/" else urlparse(self.path).path.lstrip("/")
        root = (ROOT / "web").resolve()
        target = (root / relative).resolve()
        if target != root and root not in target.parents or not target.is_file():
            return self._send(404, {"error": "Not found"})
        body = target.read_bytes()
        content_type = {".html":"text/html; charset=utf-8",".css":"text/css; charset=utf-8",".json":"application/json; charset=utf-8",".webmanifest":"application/manifest+json",".png":"image/png",".svg":"image/svg+xml"}.get(target.suffix,"application/javascript; charset=utf-8")
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self): self._api("POST")
    def do_PUT(self): self._api("PUT")
    def do_DELETE(self): self._api("DELETE")
    def log_message(self, *_args): pass


def main():
    connect().close()
    server = ThreadingHTTPServer(("127.0.0.1", 8000), Handler)
    print("Lumos application available at http://127.0.0.1:8000")
    server.serve_forever()


if __name__ == "__main__":
    main()
'''


HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="__THEME__"><title>Lumos application</title><link rel="icon" href="/favicon.png"><link rel="manifest" href="/manifest.webmanifest"><link rel="stylesheet" href="/style.css"></head>
<body><header><p class="eyebrow">__TAGLINE__</p><h1 id="app-title"></h1><p id="app-description"></p></header>
<main id="app" aria-live="polite"><p>Loading application model…</p></main><script src="/app.js"></script></body></html>
"""

CSS = """*{box-sizing:border-box}body{margin:0;padding:24px;font:16px system-ui;background:var(--lumos-bg);color:var(--lumos-text)}
header,main{max-width:900px;margin:0 auto}header{padding:20px 0}h1{font-size:2rem;margin:.2em 0}
.eyebrow{letter-spacing:.14em;color:var(--lumos-muted);font-size:.75rem;text-transform:uppercase}section{background:var(--lumos-surface);border:1px solid var(--lumos-border);border-radius:var(--lumos-radius);padding:20px;margin:20px 0}
form{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}label{display:grid;gap:6px;color:var(--lumos-muted)}
input,textarea,select{font:inherit;min-height:var(--lumos-touch);padding:10px;border:1px solid var(--lumos-border);border-radius:8px;background:var(--lumos-bg);color:var(--lumos-text)}
button{font:inherit;min-height:var(--lumos-touch);border:0;border-radius:8px;padding:10px 14px;margin:4px;background:var(--lumos-primary);color:var(--lumos-on-primary);font-weight:650;cursor:pointer}
button:focus-visible,input:focus-visible,textarea:focus-visible{outline:3px solid var(--lumos-primary);outline-offset:2px}
button.danger{background:var(--lumos-danger);color:white}.toolbar{display:flex;gap:8px;align-items:center;flex-wrap:wrap}
article{padding:12px;margin:10px 0;border:1px solid var(--lumos-border);border-radius:10px;overflow-wrap:anywhere}
article h3{margin:0 0 8px}.muted{color:var(--lumos-muted)}.error{color:var(--lumos-error)}
.empty-state{border:1px dashed var(--lumos-border);border-radius:var(--lumos-radius);padding:24px;text-align:center;color:var(--lumos-muted)}
"""

JS = r"""(() => {
"use strict";
const root=document.getElementById("app");
const esc=(value)=>String(value??"");
const el=(tag,attrs={},text)=>{const node=document.createElement(tag);for(const [key,value] of Object.entries(attrs)){if(key==="class")node.className=value;else if(key==="type"||key==="name"||key==="required"||key==="placeholder"||key==="value")node[key]=value;else node.setAttribute(key,value)}if(text!==undefined)node.textContent=text;return node};
async function request(path,options={}){const response=await fetch(path,{...options,headers:{"Content-Type":"application/json",...(options.headers||{})}});const body=await response.json();if(!response.ok)throw new Error(body.error||"Request failed");return body}
async function start(){
 const model=await (await fetch("/project-model.json")).json();
 document.title=model.project.name;document.getElementById("app-title").textContent=model.project.name;
 document.getElementById("app-description").textContent=model.project.description||model.brief.user_goal;
 root.replaceChildren();
 for(const entity of model.data_model.entities) root.appendChild(buildEntity(entity));
}
function buildEntity(entity){
 const section=el("section"),heading=el("h2",{},entity.plural_name||entity.name),form=el("form"),list=el("div"),toolbar=el("div",{class:"toolbar"}),search=el("input",{type:"search",placeholder:"Search records…"}),message=el("p",{class:"muted"}),submit=el("button",{type:"submit"},"Save record");
 let editing=null;
 section.append(heading,toolbar,form,message,list);toolbar.append(search);
 const inputs={};
 for(const field of entity.fields){
  const label=el("label",{},field.label),type=field.type==="long_text"?"textarea":field.type==="boolean"?"checkbox":field.type==="integer"||field.type==="number"?"number":field.type==="date"?"date":field.type==="email"?"email":"text";
  const input=el(type==="textarea"?"textarea":"input",{type:type==="textarea"?undefined:type,name:field.id,required:!!field.required});
  if(type==="textarea")input.rows=3;if(field.type==="number")input.step="any";
  label.append(input);form.append(label);inputs[field.id]=input;
 }
 const cancel=el("button",{type:"button"},"Cancel edit");cancel.hidden=true;form.append(submit,cancel);
 function clear(){editing=null;form.reset();cancel.hidden=true;submit.textContent="Create record"}
 cancel.addEventListener("click",clear);
 async function load(){
  try{const data=await request("/api/"+entity.id+"?q="+encodeURIComponent(search.value));list.replaceChildren();
   for(const record of data.items){const card=el("article"),title=el("h3",{},entity.name+" #"+record.id),details=el("p",{class:"muted"});
    details.textContent=entity.fields.map(f=>f.label+": "+(f.type==="boolean"?(record[f.id]?"Yes":"No"):esc(record[f.id]))).join(" · ");
    const edit=el("button",{type:"button"},"Edit"),del=el("button",{type:"button",class:"danger"},"Delete");
    edit.addEventListener("click",()=>{editing=record.id;for(const field of entity.fields){const value=record[field.id];if(field.type==="boolean")inputs[field.id].checked=!!value;else inputs[field.id].value=value??""}cancel.hidden=false;submit.textContent="Update record"});
    del.addEventListener("click",async()=>{if(!confirm("Delete this record?"))return;try{await request("/api/"+entity.id+"/"+record.id,{method:"DELETE"});await load()}catch(error){message.textContent=error.message;message.className="error"}});
    card.append(title,details,edit,del);list.append(card);
   }
   if(!data.items.length)list.append(el("p",{class:"empty-state"},"No records yet. Create the first record above."));
  }catch(error){message.textContent=error.message;message.className="error"}
 }
 form.addEventListener("submit",async event=>{event.preventDefault();const payload={};for(const field of entity.fields){const input=inputs[field.id];payload[field.id]=field.type==="boolean"?input.checked:field.type==="integer"?(input.value===""?null:Number.parseInt(input.value,10)):field.type==="number"?(input.value===""?null:Number(input.value)):input.value}
  try{await request("/api/"+entity.id+(editing?"/"+editing:""),{method:editing?"PUT":"POST",body:JSON.stringify(payload)});message.textContent="Saved.";message.className="muted";clear();await load()}catch(error){message.textContent=error.message;message.className="error"}
 });
 search.addEventListener("input",load);load();return section;
}
start().catch(error=>{root.textContent="Unable to load application: "+error.message});
})();"""

def generate(project_path: Path, output_dir: Path) -> dict[str, Any]:
    project = validate(project_path, SCHEMA)
    if project["target"]["platform"] != "web":
        raise ValueError("The generic CRUD web generator supports target.platform='web'.")
    model = validate_model(project["data_model"])
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Output directory is not empty: {output_dir}")
    tokens = design_module.resolve_design(project)
    web = output_dir / "web"
    web.mkdir(parents=True, exist_ok=True)
    design_module.write_icon_assets(tokens, web / "icons")
    (web / "favicon.png").write_bytes((web / "icons" / "favicon.png").read_bytes())
    (web / "manifest.webmanifest").write_text(design_module.web_manifest(tokens), encoding="utf-8")
    design_module.write_android_icon_resources(tokens, output_dir / "android" / "res")
    design_module.write_identity(tokens, output_dir)
    files = {
        output_dir / "server.py": _server_source(project),
        output_dir / "project.json": json.dumps(project, indent=2, ensure_ascii=False) + "\n",
        web / "project-model.json": json.dumps({"project": project["project"], "brief": project["brief"], "data_model": model}, ensure_ascii=False, indent=2) + "\n",
        web / "index.html": HTML.replace("<title>Lumos application</title>", "<title>" + html.escape(tokens["display_name"]) + "</title>").replace("__THEME__", tokens["palette"]["primary"]).replace("__TAGLINE__", html.escape(tokens["tagline"] or "Lumos App Lab")),
        web / "style.css": design_module.css_tokens(tokens) + CSS,
        web / "app.js": JS,
    }
    for path, source in files.items():
        path.write_text(source, encoding="utf-8")
    compile((output_dir / "server.py").read_text(encoding="utf-8"), str(output_dir / "server.py"), "exec")
    report = {
        "report_version": 1,
        "status": "generic_crud_application_generated",
        "generator": "generate_data_web.py",
        "project_id": project["project"]["id"],
        "adapter_id": "python-web-crud",
        "generated_files": sorted(p.relative_to(output_dir).as_posix() for p in output_dir.rglob("*") if p.is_file()),
        "design": tokens,
        "implemented_capabilities": ["contract-driven entities and fields", "create/read/update/delete records", "SQLite persistence", "search over searchable text fields", "server-side field validation", "responsive HTML/CSS/JavaScript UI", "contract design tokens, generated icon (SVG/PNG/adaptive Android) and web manifest"],
        "not_implemented": ["authentication and multi-user authorization", "deployment and TLS", "foreign-key relationships and workflows beyond entity CRUD", "production backup and migration policy"],
    }
    (output_dir / "generation-report.json").write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return report


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project",type=Path)
    parser.add_argument("--out",type=Path,required=True)
    args=parser.parse_args()
    print(json.dumps(generate(args.project,args.out),indent=2,ensure_ascii=False))


if __name__=="__main__":
    main()
