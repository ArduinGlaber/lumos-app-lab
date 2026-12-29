"""Generate an Android domain application from a contract data_model.

Composes the domain-neutral CRUD engine (generate_data_web) with the Android
WebView loopback host: the generated ``server.py`` exposes entity CRUD plus
health/project routes through the shared authenticated host, and the
generated UI waits for the per-Activity session token before calling the API.
Entity CRUD is the implemented family; relationships and workflows beyond
CRUD stay declared as not implemented in the generation report.
"""
from __future__ import annotations

import argparse
import copy
import json
import tempfile
from pathlib import Path
from typing import Any

try:
    from . import generate_data_web
    from .validate_project import validate
except ImportError:  # pragma: no cover - CLI script path
    import generate_data_web  # type: ignore[no-redef]
    from validate_project import validate  # type: ignore[no-redef]

ROOT = Path(__file__).resolve().parents[1]
SCHEMA = ROOT / "PROJECT_SPEC.schema.json"
GENERATOR_VERSION = 1

_AUTH_JS = """
let __lumosToken = null;
window.addEventListener("lumos-auth-token", event => {
  __lumosToken = event.detail;
  window.__lumosAuthReady = true;
});
async function __lumosWaitToken() {
  for (let i = 0; i < 100 && !__lumosToken; i++) {
    await new Promise(resolve => setTimeout(resolve, 100));
  }
  if (!__lumosToken) throw new Error("The Android Activity has not supplied its session token.");
  return __lumosToken;
}
"""

_REQUEST_OLD = (
    'async function request(path,options={}){const response=await fetch(path,'
    '{...options,headers:{"Content-Type":"application/json",...(options.headers||{})}});'
    'const body=await response.json();if(!response.ok)throw new Error(body.error||"Request failed");return body}'
)
_REQUEST_NEW = (
    'async function request(path,options={}){const token=await __lumosWaitToken();'
    'const response=await fetch(path,{...options,headers:{"Content-Type":"application/json",'
    '"Authorization":"Bearer "+token,...(options.headers||{})}});'
    'const body=await response.json();if(!response.ok)throw new Error(body.error||"Request failed");return body}'
)

_SERVER_TAIL = '''

# --- Android loopback composition (added by generate_android_domain) ---
from loopback_host import start_server as _start_host, stop_server as _stop_host

_crud_dispatch = dispatch


def dispatch(method, path, query, payload):
    if method == "GET" and path == "/api/health":
        return 200, {"ok": True, "app": PROJECT_ID, "message": "Domain app host is running"}
    if method == "GET" and path == "/api/project":
        return 200, {"project_id": PROJECT_ID, "entities": [e["id"] for e in MODEL["entities"]]}
    return _crud_dispatch(method, path, query, payload)


def start_server(data_dir, auth_token):
    global DB_PATH
    DB_PATH = Path(data_dir) / "application.sqlite3"
    web_dir = Path(__file__).resolve().parent / "web"
    return _start_host(data_dir, auth_token, web_dir, dispatch)


def stop_server(expected_token):
    return _stop_host(expected_token)
'''


def _require_android_domain(project: dict[str, Any]) -> None:
    target = project["target"]
    if target["platform"] != "android" or target.get("stack") not in ("auto", "python-webview"):
        raise ValueError("The Android domain generator supports target.platform='android' with stack auto/python-webview.")
    if not project.get("data_model"):
        raise ValueError("The Android domain generator requires a contract data_model; use the starter adapter otherwise.")


def generate(project_path: Path, output_dir: Path) -> dict[str, Any]:
    project = validate(project_path, SCHEMA)
    _require_android_domain(project)
    output_dir = Path(output_dir)
    if output_dir.exists() and any(output_dir.iterdir()):
        raise ValueError(f"Output directory is not empty: {output_dir}")

    # Reuse the CRUD engine through a web-target twin of the contract.
    twin = copy.deepcopy(project)
    twin["target"] = {"platform": "web", "application_type": "web", "stack": "python-web",
                      "frontend": "html-css-js", "backend": "python"}
    with tempfile.TemporaryDirectory(prefix="lumos-domain-") as temporary:
        twin_path = Path(temporary) / "contract.json"
        twin_path.write_text(json.dumps(twin, ensure_ascii=False), encoding="utf-8")
        generate_data_web.generate(twin_path, output_dir)

    # Transform the web server into the loopback-host composition.
    server_path = output_dir / "server.py"
    source = server_path.read_text(encoding="utf-8")
    source = source.split("\nclass Handler(")[0].rstrip() + "\n"
    source += f"\nPROJECT_ID = {project['project']['id']!r}\n" + _SERVER_TAIL
    server_path.write_text(source, encoding="utf-8")
    compile(source, str(server_path), "exec")

    # Make the generated UI token-aware.
    app_js = output_dir / "web" / "app.js"
    js = app_js.read_text(encoding="utf-8")
    if _REQUEST_OLD not in js:
        raise RuntimeError("Generated UI request helper changed; auth composition needs updating.")
    js = js.replace('"use strict";', '"use strict";' + _AUTH_JS, 1).replace(_REQUEST_OLD, _REQUEST_NEW)
    app_js.write_text(js, encoding="utf-8")

    (output_dir / "project.json").write_text(
        json.dumps(project, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    report = {
        "report_version": 1,
        "status": "android_domain_application_generated",
        "generator": "generate_android_domain.py",
        "generator_version": GENERATOR_VERSION,
        "project_id": project["project"]["id"],
        "adapter_id": "python-webview-domain",
        "entities": [entity["id"] for entity in project["data_model"]["entities"]],
        "generated_files": sorted(
            str(path.relative_to(output_dir))
            for path in output_dir.rglob("*") if path.is_file()
        ),
        "implemented_capabilities": [
            "contract-driven entities and typed fields",
            "create/read/update/delete records with search",
            "SQLite persistence in the app-private data directory",
            "authenticated loopback API (per-Activity token)",
            "offline HTML/CSS/JavaScript shell",
        ],
        "not_implemented": [
            "foreign-key relationships and workflows beyond entity CRUD",
            "native capabilities (camera, files, notifications) as modules",
            "production release configuration",
            "physical-device acceptance",
        ],
    }
    (output_dir / "generation-report.json").write_text(
        json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("project", type=Path)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(generate(args.project, args.out), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
