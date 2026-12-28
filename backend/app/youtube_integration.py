from __future__ import annotations

import json
import os
import threading
from pathlib import Path
from typing import Any

import keyring
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow
from googleapiclient.discovery import build

SERVICE = "AutoSurvivalEngine"
ACCOUNT = "youtube-oauth"
REDIRECT_URI = "http://127.0.0.1:8765/api/youtube/oauth/callback"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
_pending: dict[str, Flow] = {}
_lock = threading.Lock()


def _load_google_config() -> None:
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
            if key.startswith("ASE_GOOGLE_") and key not in os.environ:
                os.environ[key] = value


def _client_config() -> dict[str, Any]:
    _load_google_config()
    client_id = os.getenv("ASE_GOOGLE_CLIENT_ID", "").strip()
    client_secret = os.getenv("ASE_GOOGLE_CLIENT_SECRET", "").strip()
    if not client_id or not client_secret:
        raise RuntimeError("Set ASE_GOOGLE_CLIENT_ID and ASE_GOOGLE_CLIENT_SECRET in the private .env file.")
    return {"installed": {
        "client_id": client_id, "client_secret": client_secret,
        "auth_uri": "https://accounts.google.com/o/oauth2/auth",
        "token_uri": "https://oauth2.googleapis.com/token",
        "redirect_uris": [REDIRECT_URI],
    }}


def _flow(state: str | None = None) -> Flow:
    flow = Flow.from_client_config(_client_config(), scopes=SCOPES, state=state)
    flow.redirect_uri = REDIRECT_URI
    return flow


def begin_authorization() -> str:
    flow = _flow()
    url, state = flow.authorization_url(
        access_type="offline", include_granted_scopes="true", prompt="consent"
    )
    with _lock:
        _pending.clear()
        _pending[state] = flow
    return url


def complete_authorization(code: str, state: str) -> dict[str, Any]:
    with _lock:
        flow = _pending.pop(state, None)
    if flow is None:
        raise ValueError("OAuth state is missing, expired, or already used. Start connection again.")
    flow.fetch_token(code=code)
    credentials = flow.credentials
    payload = json.dumps({
        "token": credentials.token,
        "refresh_token": credentials.refresh_token,
        "token_uri": credentials.token_uri,
        "client_id": credentials.client_id,
        "client_secret": credentials.client_secret,
        "scopes": credentials.scopes,
    })
    keyring.set_password(SERVICE, ACCOUNT, payload)
    return channel_status()


def _credentials() -> Credentials | None:
    raw = keyring.get_password(SERVICE, ACCOUNT)
    if not raw:
        return None
    data = json.loads(raw)
    credentials = Credentials.from_authorized_user_info(data, scopes=SCOPES)
    if not credentials.valid and credentials.refresh_token:
        from google.auth.transport.requests import Request
        credentials.refresh(Request())
        keyring.set_password(SERVICE, ACCOUNT, credentials.to_json())
    return credentials


def disconnect() -> None:
    try:
        keyring.delete_password(SERVICE, ACCOUNT)
    except keyring.errors.PasswordDeleteError:
        pass


def channel_status() -> dict[str, Any]:
    credentials = _credentials()
    if credentials is None:
        return {"connected": False, "channel": None}
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    response = youtube.channels().list(part="snippet,statistics", mine=True).execute()
    items = response.get("items", [])
    if not items:
        return {"connected": False, "channel": None}
    channel = items[0]
    stats = channel.get("statistics", {})
    return {
        "connected": True,
        "channel": {
            "id": channel["id"],
            "title": channel.get("snippet", {}).get("title", "YouTube channel"),
            "views": int(stats.get("viewCount", 0)),
            "subscribers": int(stats["subscriberCount"]) if "subscriberCount" in stats else None,
            "videos": int(stats.get("videoCount", 0)),
        },
    }


def analytics_summary(days: int = 28) -> dict[str, Any]:
    credentials = _credentials()
    if credentials is None:
        raise RuntimeError("YouTube channel is not connected.")
    from datetime import date, timedelta
    end = date.today() - timedelta(days=2)
    start = end - timedelta(days=days - 1)
    analytics = build("youtubeAnalytics", "v2", credentials=credentials, cache_discovery=False)
    result = analytics.reports().query(
        ids="channel==MINE", startDate=start.isoformat(), endDate=end.isoformat(),
        metrics="views,estimatedMinutesWatched,subscribersGained",
        dimensions="day", sort="day",
    ).execute()
    rows = result.get("rows", [])
    return {
        "start_date": start.isoformat(), "end_date": end.isoformat(),
        "views": sum(int(row[1]) for row in rows),
        "watch_time_hours": round(sum(float(row[2]) for row in rows) / 60, 2),
        "subscribers_gained": sum(int(row[3]) for row in rows),
        "daily": [{"date": row[0], "views": int(row[1]),
                   "watch_time_minutes": float(row[2]), "subscribers_gained": int(row[3])}
                  for row in rows],
    }
