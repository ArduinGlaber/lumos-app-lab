"""Field Notes application composition for the shared Android WebView host."""
from pathlib import Path

from loopback_host import (
    create_handler as create_host_handler,
    start_server as start_host,
    stop_server as stop_host,
)
from notes_api import create_notes_dispatcher


def create_handler(data_dir, auth_state, web_dir=None):
    """Compatibility entry point used by the Field Notes HTTP contract tests."""
    assets = Path(web_dir) if web_dir is not None else Path(__file__).resolve().parent / "web"
    dispatcher = create_notes_dispatcher(data_dir)
    return create_host_handler(assets, auth_state, dispatcher)


def start_server(data_dir, auth_token):
    """Start the shared authenticated transport with the Notes-specific API."""
    assets = Path(__file__).resolve().parent / "web"
    dispatcher = create_notes_dispatcher(data_dir)
    return start_host(data_dir, auth_token, assets, dispatcher)


def stop_server(expected_token):
    return stop_host(expected_token)
