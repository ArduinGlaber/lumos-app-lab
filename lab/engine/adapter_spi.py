"""Executable adapter contract (SPI) over the declarative registry.

The registry (lab/adapters/registry.json) declares what each adapter claims.
This module binds every *implemented* adapter to a real generator callable
with one uniform signature::

    generate(contract_path: Path, output_dir: Path) -> dict  # report

Planned adapters resolve to ``None`` so callers must report an honest
blocked state instead of improvising. Adding a stack means registering its
generator here and declaring it in the registry; the orchestrator and
project creation never import concrete generators directly.
"""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

try:  # package import (lab.engine.*) and script import (engine on sys.path)
    from . import generate_android_domain, generate_data_web, generate_flutter, generate_flutter_quote, generate_kotlin, generate_web_python, generate_webview_starter
    from .validate_project import load_adapter_registry
except ImportError:  # pragma: no cover - exercised by CLI scripts
    import generate_android_domain  # type: ignore[no-redef]
    import generate_data_web  # type: ignore[no-redef]
    import generate_flutter  # type: ignore[no-redef]
    import generate_flutter_quote  # type: ignore[no-redef]
    import generate_kotlin  # type: ignore[no-redef]
    import generate_web_python  # type: ignore[no-redef]
    import generate_webview_starter  # type: ignore[no-redef]
    from validate_project import load_adapter_registry  # type: ignore[no-redef]

GenerateFn = Callable[[Path, Path], dict[str, Any]]


def _notes_generate(contract_path: Path, output_dir: Path) -> dict[str, Any]:
    contract = json.loads(contract_path.read_text(encoding="utf-8"))
    return generate_web_python.generate(contract, output_dir)


# adapter_id -> generator. Keys must match implemented registry entries;
# tests enforce that the two never drift apart.
GENERATORS: dict[str, GenerateFn] = {
    "python-webview": _notes_generate,
    "python-webview-starter": generate_webview_starter.generate,
    "python-web-crud": generate_data_web.generate,
    "python-webview-domain": generate_android_domain.generate,
    "flutter": generate_flutter.generate,
    "flutter-quote": generate_flutter_quote.generate,
    "kotlin-native": generate_kotlin.generate,
}


@dataclass(frozen=True)
class Adapter:
    """One registry entry plus its executable binding, if implemented."""

    id: str
    stack: str
    status: str
    platforms: tuple[str, ...]
    domains: tuple[str, ...]
    capabilities: tuple[str, ...]
    platform_blockers: tuple[str, ...]
    generate: GenerateFn | None

    @property
    def implemented(self) -> bool:
        return self.status == "implemented" and self.generate is not None


def load_adapters(registry_path: Path | None = None) -> dict[str, Adapter]:
    registry = load_adapter_registry(registry_path)
    adapters: dict[str, Adapter] = {}
    for entry in registry.get("adapters", []):
        adapter_id = entry["id"]
        adapters[adapter_id] = Adapter(
            id=adapter_id,
            stack=entry.get("stack", ""),
            status=entry.get("status", ""),
            platforms=tuple(entry.get("platforms", [])),
            domains=tuple(entry.get("domains", [])),
            capabilities=tuple(entry.get("capabilities", [])),
            platform_blockers=tuple(entry.get("platform_blockers", [])),
            generate=GENERATORS.get(adapter_id),
        )
    return adapters


def get_adapter(adapter_id: str | None, registry_path: Path | None = None) -> Adapter | None:
    if not adapter_id:
        return None
    return load_adapters(registry_path).get(adapter_id)
