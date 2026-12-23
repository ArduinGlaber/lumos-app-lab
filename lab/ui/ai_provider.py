"""Server-side OpenAI-compatible chat provider for Lumos App Lab.

Credentials are read only from the process environment and are never returned to
the browser or written to the project database.
"""
from __future__ import annotations

import json
import os
from typing import Any, Mapping
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


MAX_MESSAGES = 20
MAX_MESSAGE_CHARS = 12_000
MAX_TOTAL_CHARS = 32_000
MAX_RESPONSE_BYTES = 1_000_000
DEFAULT_BASE_URL = "https://api.openai.com/v1"


class AIProviderError(RuntimeError):
    """A safe, user-facing provider configuration or request error."""


class AIProviderNotConfigured(AIProviderError):
    """Required server-side provider settings are missing."""


def provider_settings(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    env = os.environ if environ is None else environ
    base_url = env.get("LUMOS_AI_BASE_URL", DEFAULT_BASE_URL).strip().rstrip("/")
    api_key = env.get("LUMOS_AI_API_KEY", "").strip()
    model = env.get("LUMOS_AI_MODEL", "").strip()
    if not api_key or not model:
        return {"configured": False, "model": None}
    parsed = urlsplit(base_url)
    local_http = parsed.scheme == "http" and parsed.hostname in {"127.0.0.1", "localhost", "::1"}
    if parsed.scheme != "https" and not local_http:
        raise AIProviderError("LUMOS_AI_BASE_URL must use HTTPS (HTTP is allowed only for loopback testing).")
    if not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
        raise AIProviderError("LUMOS_AI_BASE_URL is invalid.")
    return {"configured": True, "model": model, "base_url": base_url, "api_key": api_key}


def public_provider_status(environ: Mapping[str, str] | None = None) -> dict[str, Any]:
    settings = provider_settings(environ)
    return {"configured": settings["configured"], "model": settings["model"]}


def validate_messages(messages: Any) -> list[dict[str, str]]:
    if not isinstance(messages, list) or not messages or len(messages) > MAX_MESSAGES:
        raise ValueError(f"messages must contain between 1 and {MAX_MESSAGES} entries.")
    normalized: list[dict[str, str]] = []
    total = 0
    for item in messages:
        if not isinstance(item, dict) or set(item) != {"role", "content"}:
            raise ValueError("Each message must contain only role and content.")
        role, content = item["role"], item["content"]
        if not isinstance(role, str) or role not in {"user", "assistant"} or not isinstance(content, str) or not content.strip():
            raise ValueError("Messages must have a user/assistant role and non-empty text.")
        if len(content) > MAX_MESSAGE_CHARS:
            raise ValueError("A message exceeds the 12,000-character limit.")
        total += len(content)
        normalized.append({"role": role, "content": content.strip()})
    if normalized[-1]["role"] != "user":
        raise ValueError("The latest message must come from the user.")
    if total > MAX_TOTAL_CHARS:
        raise ValueError("Conversation history exceeds the 32,000-character limit.")
    return normalized


def complete_message(
    messages: Any,
    system_prompt: str,
    tools: list[dict[str, Any]] | None = None,
    environ: Mapping[str, str] | None = None,
    opener=urlopen,
) -> dict[str, Any]:
    history = validate_messages(messages)
    settings = provider_settings(environ)
    if not settings["configured"]:
        raise AIProviderNotConfigured(
            "AI is not configured. Set LUMOS_AI_API_KEY and LUMOS_AI_MODEL in the server environment."
        )
    payload: dict[str, Any] = {
        "model": settings["model"],
        "messages": [{"role": "system", "content": system_prompt}, *history],
        "temperature": 0.2,
    }
    if tools:
        payload["tools"] = tools
        payload["tool_choice"] = "auto"
    request = Request(
        settings["base_url"] + "/chat/completions",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Authorization": "Bearer " + settings["api_key"],
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
        method="POST",
    )
    try:
        with opener(request, timeout=45) as response:
            raw = response.read(MAX_RESPONSE_BYTES + 1)
        if len(raw) > MAX_RESPONSE_BYTES:
            raise AIProviderError("AI provider response exceeded the 1 MB limit.")
        result = json.loads(raw.decode("utf-8"))
    except HTTPError as error:
        raise AIProviderError(f"AI provider returned HTTP {error.code}. Check its configuration and quota.") from None
    except (URLError, TimeoutError, OSError):
        raise AIProviderError("AI provider could not be reached. Check the server connection and provider URL.") from None
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise AIProviderError("AI provider returned an invalid response.") from None
    try:
        message = result["choices"][0]["message"]
    except (KeyError, IndexError, TypeError):
        raise AIProviderError("AI provider response did not contain an assistant message.") from None
    if not isinstance(message, dict):
        raise AIProviderError("AI provider returned an invalid assistant message.")
    content = message.get("content")
    tool_calls = message.get("tool_calls", [])
    if content is not None and not isinstance(content, str):
        raise AIProviderError("AI provider returned an invalid assistant message.")
    if not isinstance(tool_calls, list):
        raise AIProviderError("AI provider returned invalid tool calls.")
    normalized_content = content.strip() if isinstance(content, str) else ""
    if not normalized_content and not tool_calls:
        raise AIProviderError("AI provider returned an empty assistant message.")
    return {"content": normalized_content, "tool_calls": tool_calls}


def complete(
    messages: Any,
    system_prompt: str,
    environ: Mapping[str, str] | None = None,
    opener=urlopen,
) -> str:
    result = complete_message(messages, system_prompt, environ=environ, opener=opener)
    if result["tool_calls"]:
        raise AIProviderError("Unexpected tool call from a chat-only request.")
    return result["content"]
