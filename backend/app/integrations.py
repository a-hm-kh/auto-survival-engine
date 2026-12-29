"""Local OS-backed API credential storage."""
from __future__ import annotations

from typing import Final

import keyring

SERVICE: Final[str] = "AutoSurvivalEngine"
PROVIDERS: Final[dict[str, dict[str, str]]] = {
    "gemini": {"label": "Google Gemini", "purpose": "Research synthesis and script writing", "env": "GEMINI_API_KEY"},
    "youtube": {"label": "YouTube Data API", "purpose": "Competitor and topic-demand analysis", "env": "YOUTUBE_API_KEY"},
    "tavily": {"label": "Tavily Search", "purpose": "Web research and source discovery", "env": "TAVILY_API_KEY"},
}


def configured_providers() -> list[dict[str, object]]:
    result = []
    for provider, meta in PROVIDERS.items():
        value = keyring.get_password(SERVICE, provider)
        result.append({"id": provider, **meta, "configured": bool(value)})
    return result


def save_api_key(provider: str, api_key: str) -> None:
    if provider not in PROVIDERS:
        raise ValueError("Unsupported integration provider")
    value = api_key.strip()
    if len(value) < 12 or len(value) > 512 or any(ch.isspace() for ch in value):
        raise ValueError("API key must be 12–512 characters without whitespace")
    keyring.set_password(SERVICE, provider, value)


def get_api_key(provider: str) -> str:
    if provider not in PROVIDERS:
        raise ValueError("Unsupported integration provider")
    value = keyring.get_password(SERVICE, provider)
    if not value:
        raise RuntimeError(f"{PROVIDERS[provider]['label']} API key is not configured")
    return value


def delete_api_key(provider: str) -> None:
    if provider not in PROVIDERS:
        raise ValueError("Unsupported integration provider")
    try:
        keyring.delete_password(SERVICE, provider)
    except keyring.errors.PasswordDeleteError:
        pass
