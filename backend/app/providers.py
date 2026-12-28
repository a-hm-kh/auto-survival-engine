from __future__ import annotations

import asyncio
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any


class LLMConfigurationError(RuntimeError):
    pass


class LLMRequestError(RuntimeError):
    pass


def load_llm_config() -> None:
    """Load per-user config first, then repository .env; process env always wins."""
    candidates = [
        Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / ".env",
        Path(__file__).resolve().parents[2] / ".env",
    ]
    for path in candidates:
        if not path.is_file():
            continue
        for raw_line in path.read_text(encoding="utf-8").splitlines():
            line = raw_line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, value = line.split("=", 1)
            key, value = key.strip(), value.strip()
            if value.startswith(("'", '"')) and value.endswith(("'", '"')) and len(value) >= 2:
                value = value[1:-1]
            if key.startswith("ASE_LLM_") and key not in os.environ:
                os.environ[key] = value


def llm_is_configured() -> bool:
    load_llm_config()
    return bool(os.getenv("ASE_LLM_MODEL", "").strip())


def _chat_sync(messages: list[dict[str, str]]) -> str:
    load_llm_config()
    model = os.getenv("ASE_LLM_MODEL", "").strip()
    if not model:
        raise LLMConfigurationError(
            "No model configured. Add ASE_LLM_MODEL to the local AutoSurvivalEngine .env file."
        )
    base_url = os.getenv("ASE_LLM_BASE_URL", "http://127.0.0.1:11434/v1").rstrip("/")
    api_key = os.getenv("ASE_LLM_API_KEY", "").strip()
    url = base_url if base_url.endswith("/chat/completions") else f"{base_url}/chat/completions"
    body: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0.75,
        "response_format": {"type": "json_object"},
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            **({"Authorization": f"Bearer {api_key}"} if api_key else {}),
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            data = json.loads(response.read().decode("utf-8"))
    except urllib.error.HTTPError as error:
        detail = error.read().decode("utf-8", errors="replace")[:1000]
        raise LLMRequestError(f"Model server returned HTTP {error.code}: {detail}") from error
    except (urllib.error.URLError, TimeoutError) as error:
        raise LLMRequestError(f"Could not reach model server: {error}") from error
    except json.JSONDecodeError as error:
        raise LLMRequestError("Model server returned invalid JSON.") from error
    try:
        return data["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError) as error:
        raise LLMRequestError("Model response did not contain choices[0].message.content.") from error


async def chat_json(messages: list[dict[str, str]]) -> dict[str, Any]:
    raw = await asyncio.to_thread(_chat_sync, messages)
    try:
        result = json.loads(raw)
    except json.JSONDecodeError as error:
        raise LLMRequestError("Model response was not valid JSON. Retry the job.") from error
    if not isinstance(result, dict):
        raise LLMRequestError("Model response JSON must be an object.")
    return result
