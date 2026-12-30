#!/usr/bin/env python3
"""Generate panel/panel.json for the Lumos factory panel (Phase 6B).

Reads only public repository state: example contracts, the adapter
registry and ODD task documents. No tokens, no secrets, no private data:
the panel is published on GitHub Pages from a public repository, so
everything in panel.json must be safe to show anyone.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

try:
    from . import design as design_module
except ImportError:  # pragma: no cover - CLI script path
    import design as design_module  # type: ignore[no-redef]

REPO_URL = "https://github.com/ArduinGlaber/lumos-app-lab"


def build_panel_data(repo_root: Path) -> dict[str, Any]:
    repo_root = Path(repo_root)
    projects = []
    for path in sorted((repo_root / "lab" / "examples").glob("*.project.json")):
        contract = json.loads(path.read_text(encoding="utf-8"))
        tokens = design_module.resolve_design(contract)
        target = contract.get("target", {})
        projects.append({
            "id": contract["project"]["id"],
            "display_name": tokens["display_name"],
            "tagline": tokens["tagline"],
            "domain": contract["project"].get("domain", ""),
            "platform": target.get("platform", ""),
            "stack": target.get("stack", ""),
            "icon": tokens["icon"]["background"],
            "initials": tokens["icon"]["initials"],
            "entities": [e["id"] for e in
                         contract.get("data_model", {}).get("entities", [])],
            "contract_path": f"lab/examples/{path.name}",
        })
    registry = json.loads(
        (repo_root / "lab" / "adapters" / "registry.json").read_text(encoding="utf-8"))
    adapters = [{
        "id": a["id"],
        "status": a.get("status", ""),
        "platforms": a.get("platforms", []),
        "capabilities": a.get("capabilities", []),
        "blockers": a.get("platform_blockers", []),
    } for a in registry.get("adapters", [])]
    phases = []
    odd_dir = repo_root / "odd" / "tasks"
    if odd_dir.exists():
        for path in sorted(odd_dir.glob("*.md")):
            text = path.read_text(encoding="utf-8")
            done = text.count("- [x]")
            pending = text.count("- [ ]")
            phases.append({"name": path.stem, "tasks_done": done,
                           "tasks_pending": pending})
    return {
        "panel_version": 1,
        "factory": "Lumos App Lab",
        "note": "Datos públicos del repositorio; sin credenciales ni datos privados.",
        "projects": projects,
        "adapters": adapters,
        "phases": phases,
        "links": {
            "repository": REPO_URL,
            "actions": f"{REPO_URL}/actions",
            "pull_requests": f"{REPO_URL}/pulls",
            "work_order": f"{REPO_URL}/issues/new?template=work-order.yml",
            "work_order_guide": f"{REPO_URL}/blob/main/docs/work-order.md",
        },
    }


def write_panel(repo_root: Path, output: Path) -> dict[str, Any]:
    data = build_panel_data(repo_root)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(data, indent=1, ensure_ascii=False) + "\n",
                      encoding="utf-8")
    return data


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args()
    out = args.out or args.repo / "panel" / "panel.json"
    data = write_panel(args.repo, out)
    print(f"panel.json: {len(data['projects'])} projects, "
          f"{len(data['adapters'])} adapters -> {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
