"""YouTube OAuth, scheduled uploads and first-party channel learning."""
from __future__ import annotations

import json
import logging
import re
import secrets
import sqlite3
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import mean
from typing import Any
from urllib.parse import urlencode
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
import keyring
from PIL import Image

from backend.app import integrations

SERVICE = "AutoSurvivalEngine.YouTube"
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube.force-ssl",
    "https://www.googleapis.com/auth/youtube.readonly",
    "https://www.googleapis.com/auth/yt-analytics.readonly",
]
REDIRECT_URI = "http://127.0.0.1:8765/api/youtube/oauth/callback"
UPLOAD_CHUNK_SIZE = 8 * 1024 * 1024
AUTH_URL = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_URL = "https://oauth2.googleapis.com/token"
DATA_API = "https://www.googleapis.com/youtube/v3"
ANALYTICS_API = "https://youtubeanalytics.googleapis.com/v2/reports"
REPORTING_API = "https://youtubereporting.googleapis.com/v1"
THUMBNAIL_REACH_REPORT = "channel_reach_basic_a1"
ROOT = Path(__file__).resolve().parents[2]
WORKSPACE = ROOT / "workspace"
PRIVATE_DATA = ROOT / "private_data"
DB_PATH = PRIVATE_DATA / "channel_learning.sqlite3"
_pending_states: dict[str, datetime] = {}
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
logger = logging.getLogger(__name__)


def _db() -> sqlite3.Connection:
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    legacy_db = WORKSPACE / "channel_learning.sqlite3"
    if legacy_db.exists():
        if not DB_PATH.exists():
            legacy_db.replace(DB_PATH)
        else:
            legacy_db.unlink()
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS video_snapshots (
            video_id TEXT NOT NULL, snapshot_date TEXT NOT NULL,
            views INTEGER NOT NULL, likes INTEGER NOT NULL, comments INTEGER NOT NULL,
            average_view_duration REAL, average_view_percentage REAL,
            PRIMARY KEY(video_id, snapshot_date)
        )
    """)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS channel_daily (
            snapshot_date TEXT PRIMARY KEY, views INTEGER NOT NULL,
            watch_minutes REAL NOT NULL, average_view_duration REAL NOT NULL,
            subscribers_gained INTEGER NOT NULL
        )
    """)
    conn.commit()
    return conn


def save_oauth_client(client_id: str, client_secret: str) -> None:
    client_id, client_secret = client_id.strip(), client_secret.strip()
    if not client_id or len(client_id) > 512 or not client_secret or len(client_secret) > 512:
        raise ValueError("Enter a valid Google OAuth client ID and client secret.")
    previous_id = keyring.get_password(SERVICE, "client_id")
    previous_secret = keyring.get_password(SERVICE, "client_secret")
    if previous_id and (previous_id != client_id or previous_secret != client_secret):
        for name in ("oauth_token", "auto_publish", "auto_upload_after_render", "posting_recommendations", "learning_timezone"):
            try:
                keyring.delete_password(SERVICE, name)
            except keyring.errors.PasswordDeleteError:
                pass
    keyring.set_password(SERVICE, "client_id", client_id)
    keyring.set_password(SERVICE, "client_secret", client_secret)


def oauth_status(refresh: bool = False) -> dict[str, Any]:
    token = _load_token(required=False)
    connected = bool(token and token.get("refresh_token"))
    status_message = ""
    channel = token.get("channel", {}) if token else {}
    if refresh and connected:
        try:
            # Do not trust the cached channel title: verify the live channel with
            # channels.list(mine=true) whenever the user explicitly refreshes.
            channel = channel_profile()
            token["channel"] = channel
            keyring.set_password(SERVICE, "oauth_token", json.dumps(token))
        except RuntimeError as exc:
            if "No YouTube channel was found" in str(exc):
                for name in ("oauth_token", "auto_publish", "auto_upload_after_render",
                             "posting_recommendations", "learning_timezone"):
                    try:
                        keyring.delete_password(SERVICE, name)
                    except keyring.errors.PasswordDeleteError:
                        pass
                connected = False
                channel = {}
                status_message = "No YouTube channel was found for this Google account. The saved channel connection was cleared."
            else:
                status_message = "Could not verify the live YouTube channel: " + str(exc)
        except httpx.HTTPError as exc:
            status_message = "Could not verify the live YouTube channel because Google returned a network/API error: " + str(exc)
    return {
        "client_configured": bool(keyring.get_password(SERVICE, "client_id")
                                  and keyring.get_password(SERVICE, "client_secret")),
        "connected": connected,
        "auto_publish_enabled": keyring.get_password(SERVICE, "auto_publish") == "true",
        "auto_upload_after_render": keyring.get_password(SERVICE, "auto_upload_after_render") == "true",
        "channel": channel,
        "status_message": status_message,
    }


def set_auto_publish_enabled(enabled: bool) -> dict[str, bool]:
    keyring.set_password(SERVICE, "auto_publish", "true" if enabled else "false")
    if not enabled:
        keyring.set_password(SERVICE, "auto_upload_after_render", "false")
    return {"auto_publish_enabled": enabled}


def set_auto_upload_after_render(enabled: bool) -> dict[str, bool]:
    if enabled and keyring.get_password(SERVICE, "auto_publish") != "true":
        raise RuntimeError("Enable scheduled publishing before automatic upload after render.")
    if enabled and not oauth_status()["connected"]:
        raise RuntimeError("Connect your YouTube channel before enabling automatic uploads.")
    keyring.set_password(SERVICE, "auto_upload_after_render", "true" if enabled else "false")
    return {"auto_upload_after_render": enabled}


def _load_token(required: bool = True) -> dict[str, Any] | None:
    raw = keyring.get_password(SERVICE, "oauth_token")
    if not raw:
        if required:
            raise RuntimeError("Connect your YouTube channel with Google OAuth first.")
        return None
    try:
        return json.loads(raw)
    except json.JSONDecodeError as exc:
        raise RuntimeError("Stored YouTube OAuth token is invalid; disconnect and reconnect.") from exc


def start_oauth() -> dict[str, str]:
    client_id = keyring.get_password(SERVICE, "client_id")
    if not client_id or not keyring.get_password(SERVICE, "client_secret"):
        raise RuntimeError("Save your Google OAuth client ID and secret first.")
    state = secrets.token_urlsafe(32)
    _pending_states[state] = datetime.now(timezone.utc) + timedelta(minutes=10)
    params = {
        "client_id": client_id, "redirect_uri": REDIRECT_URI,
        "response_type": "code", "scope": " ".join(SCOPES),
        "access_type": "offline", "prompt": "consent",
        "include_granted_scopes": "true", "state": state,
    }
    return {"authorization_url": AUTH_URL + "?" + urlencode(params), "state": state}


def complete_oauth(code: str, state: str) -> dict[str, Any]:
    expires = _pending_states.pop(state, None)
    if not expires or expires < datetime.now(timezone.utc):
        raise ValueError("OAuth state is missing, expired or already used. Start connection again.")
    client_id = keyring.get_password(SERVICE, "client_id")
    client_secret = keyring.get_password(SERVICE, "client_secret")
    if not client_id or not client_secret:
        raise RuntimeError("Google OAuth client credentials are not configured.")
    response = httpx.post(TOKEN_URL, data={
        "code": code, "client_id": client_id, "client_secret": client_secret,
        "redirect_uri": REDIRECT_URI, "grant_type": "authorization_code",
    }, timeout=30)
    response.raise_for_status()
    token = response.json()
    if not token.get("refresh_token"):
        raise RuntimeError("Google did not return a refresh token. Revoke app access and reconnect with consent.")
    granted = set(token.get("scope", "").split())
    missing = set(SCOPES) - granted
    if missing:
        raise RuntimeError("Google did not grant every requested YouTube scope: " + ", ".join(sorted(missing)))
    token["expires_at"] = (datetime.now(timezone.utc) +
                           timedelta(seconds=int(token.get("expires_in", 3600)))).timestamp()
    keyring.set_password(SERVICE, "oauth_token", json.dumps(token))
    channel = channel_profile()
    token["channel"] = channel
    keyring.set_password(SERVICE, "oauth_token", json.dumps(token))
    return {"connected": True, "channel": channel}


def disconnect() -> dict[str, bool]:
    token = _load_token(required=False)
    if token and token.get("refresh_token"):
        try:
            httpx.post("https://oauth2.googleapis.com/revoke",
                       data={"token": token["refresh_token"]}, timeout=15)
        except httpx.HTTPError:
            pass
    for name in ("oauth_token", "auto_publish", "auto_upload_after_render", "posting_recommendations", "learning_timezone"):
        try:
            keyring.delete_password(SERVICE, name)
        except keyring.errors.PasswordDeleteError:
            pass
    return {"connected": False, "auto_publish_enabled": False}


def _access_token() -> str:
    token = _load_token()
    if token.get("access_token") and token.get("expires_at", 0) > datetime.now(timezone.utc).timestamp() + 60:
        return token["access_token"]
    refresh = token.get("refresh_token")
    if not refresh:
        raise RuntimeError("YouTube OAuth refresh token is missing; reconnect the channel.")
    try:
        response = httpx.post(TOKEN_URL, data={
            "client_id": keyring.get_password(SERVICE, "client_id"),
            "client_secret": keyring.get_password(SERVICE, "client_secret"),
            "refresh_token": refresh, "grant_type": "refresh_token",
        }, timeout=30)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        for name in ("oauth_token", "auto_publish", "auto_upload_after_render"):
            try:
                keyring.delete_password(SERVICE, name)
            except keyring.errors.PasswordDeleteError:
                pass
        raise RuntimeError("YouTube authorization expired or was revoked. Reconnect the channel in Channel & Publishing.") from exc
    refreshed = response.json()
    token.update(refreshed)
    token["refresh_token"] = refresh
    token["expires_at"] = (datetime.now(timezone.utc) +
                           timedelta(seconds=int(refreshed.get("expires_in", 3600)))).timestamp()
    keyring.set_password(SERVICE, "oauth_token", json.dumps(token))
    return token["access_token"]


def _authorized_request(method: str, url: str, **kwargs: Any) -> httpx.Response:
    headers = dict(kwargs.pop("headers", {}))
    headers["Authorization"] = "Bearer " + _access_token()
    response = httpx.request(method, url, headers=headers, timeout=httpx.Timeout(600, connect=30), **kwargs)
    if response.status_code == 401:
        token = _load_token()
        token["expires_at"] = 0
        keyring.set_password(SERVICE, "oauth_token", json.dumps(token))
        headers["Authorization"] = "Bearer " + _access_token()
        response = httpx.request(method, url, headers=headers, timeout=60, **kwargs)
    response.raise_for_status()
    return response


def channel_profile() -> dict[str, Any]:
    response = _authorized_request("GET", DATA_API + "/channels",
                                    params={"part": "snippet,statistics,contentDetails", "mine": "true"})
    items = response.json().get("items", [])
    if not items:
        raise RuntimeError("No YouTube channel was found for this Google account.")
    item = items[0]
    return {
        "channel_id": item["id"],
        "title": item.get("snippet", {}).get("title", ""),
        "custom_url": item.get("snippet", {}).get("customUrl", ""),
        "subscribers": int(item.get("statistics", {}).get("subscriberCount", 0)),
        "views": int(item.get("statistics", {}).get("viewCount", 0)),
        "video_count": int(item.get("statistics", {}).get("videoCount", 0)),
        "uploads_playlist": item.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads", ""),
    }


def _parse_utc(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).astimezone(timezone.utc)



def _upload_resumable(upload_url: str, video_path: Path) -> dict[str, Any]:
    """Upload 8 MiB chunks and recover the server-acknowledged byte range."""
    size = video_path.stat().st_size
    offset = 0
    attempts = 0

    def send(method: str, headers: dict[str, str], content: bytes) -> httpx.Response:
        token = _access_token()
        request_headers = {"Authorization": "Bearer " + token, **headers}
        response = httpx.request(method, upload_url, headers=request_headers,
                                 content=content, timeout=httpx.Timeout(600, connect=30))
        if response.status_code == 401:
            stored = _load_token()
            stored["expires_at"] = 0
            keyring.set_password(SERVICE, "oauth_token", json.dumps(stored))
            request_headers["Authorization"] = "Bearer " + _access_token()
            response = httpx.request(method, upload_url, headers=request_headers,
                                     content=content, timeout=httpx.Timeout(600, connect=30))
        return response

    def acknowledged_offset(response: httpx.Response) -> int:
        value = response.headers.get("Range", "")
        if not value:
            return 0
        try:
            return int(value.rsplit("-", 1)[1]) + 1
        except (ValueError, IndexError):
            raise RuntimeError("YouTube returned an invalid resumable upload range.")

    with video_path.open("rb") as handle:
        while offset < size:
            handle.seek(offset)
            chunk = handle.read(min(UPLOAD_CHUNK_SIZE, size - offset))
            end = offset + len(chunk) - 1
            headers = {
                "Content-Type": "video/mp4",
                "Content-Length": str(len(chunk)),
                "Content-Range": f"bytes {offset}-{end}/{size}",
            }
            try:
                response = send("PUT", headers, chunk)
            except httpx.HTTPError:
                attempts += 1
                if attempts > 3:
                    raise
                time.sleep(min(2 ** attempts, 8))
                status = send("PUT", {"Content-Length": "0",
                                      "Content-Range": f"bytes */{size}"}, b"")
                if status.status_code in (200, 201):
                    return status.json()
                if status.status_code != 308:
                    status.raise_for_status()
                    raise RuntimeError("Unexpected YouTube upload-status response.")
                offset = acknowledged_offset(status)
                continue
            if response.status_code in (200, 201):
                return response.json()
            if response.status_code == 308:
                next_offset = acknowledged_offset(response)
                if next_offset <= offset and not response.headers.get("Range"):
                    attempts += 1
                    if attempts > 3:
                        raise RuntimeError("YouTube has not acknowledged uploaded bytes; retry limit reached.")
                    time.sleep(min(2 ** attempts, 8))
                else:
                    attempts = 0
                offset = next_offset
                continue
            if response.status_code >= 500 or response.status_code == 429:
                attempts += 1
                if attempts > 3:
                    response.raise_for_status()
                time.sleep(min(2 ** attempts, 8))
                status = send("PUT", {"Content-Length": "0",
                                      "Content-Range": f"bytes */{size}"}, b"")
                if status.status_code in (200, 201):
                    return status.json()
                if status.status_code != 308:
                    status.raise_for_status()
                offset = acknowledged_offset(status)
                continue
            response.raise_for_status()
    raise RuntimeError("YouTube upload ended without a completed video response.")


def upload_scheduled_video(video_path: Path, title: str, description: str,
                            tags: list[str], scheduled_at: str,
                            category_id: str = "27") -> dict[str, Any]:
    if not video_path.is_file() or video_path.suffix.lower() != ".mp4":
        raise ValueError("A rendered MP4 file is required.")
    if keyring.get_password(SERVICE, "auto_publish") != "true":
        raise RuntimeError("Enable scheduled publishing explicitly in Channel & Publishing first.")
    try:
        publish_time = _parse_utc(scheduled_at)
    except (ValueError, TypeError) as exc:
        raise ValueError("Choose a valid scheduled date and time with a timezone.") from exc
    if publish_time < datetime.now(timezone.utc) + timedelta(minutes=10):
        raise ValueError("Schedule the video at least 10 minutes in the future.")
    metadata = {
        "snippet": {"title": title.strip(), "description": description[:5000],
                    "tags": [x.strip()[:100] for x in tags[:30] if x.strip()],
                    "categoryId": category_id},
        "status": {"privacyStatus": "private",
                   "publishAt": publish_time.isoformat(timespec="seconds").replace("+00:00", "Z"),
                   "selfDeclaredMadeForKids": False},
    }
    size = video_path.stat().st_size
    init = _authorized_request(
        "POST", "https://www.googleapis.com/upload/youtube/v3/videos",
        params={"uploadType": "resumable", "part": "snippet,status"},
        headers={"Content-Type": "application/json; charset=UTF-8",
                 "X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
        json=metadata,
    )
    upload_url = init.headers.get("Location")
    if not upload_url:
        raise RuntimeError("YouTube did not return a resumable upload URL.")
    item = _upload_resumable(upload_url, video_path)
    return {"video_id": item.get("id"), "title": title,
            "scheduled_at": metadata["status"]["publishAt"],
            "privacy_status": item.get("status", {}).get("privacyStatus", "private"),
            "url": "https://www.youtube.com/watch?v=" + item.get("id", "")}


def list_recent_videos(max_results: int = 25) -> list[dict[str, Any]]:
    profile = channel_profile()
    playlist_id = profile["uploads_playlist"]
    if not playlist_id:
        return []
    playlist = _authorized_request("GET", DATA_API + "/playlistItems",
                                    params={"part": "snippet,contentDetails",
                                            "playlistId": playlist_id, "maxResults": min(max_results, 50)})
    ids = [x.get("contentDetails", {}).get("videoId") for x in playlist.json().get("items", [])]
    ids = [x for x in ids if x]
    if not ids:
        return []
    videos = _authorized_request("GET", DATA_API + "/videos",
                                 params={"part": "snippet,statistics,status,contentDetails",
                                         "id": ",".join(ids)})
    return [{
        "video_id": x["id"], "title": x.get("snippet", {}).get("title", ""),
        "description": x.get("snippet", {}).get("description", ""),
        "tags": x.get("snippet", {}).get("tags", []),
        "published_at": x.get("snippet", {}).get("publishedAt", ""),
        "views": int(x.get("statistics", {}).get("viewCount", 0)),
        "likes": int(x.get("statistics", {}).get("likeCount", 0)),
        "comments": int(x.get("statistics", {}).get("commentCount", 0)),
        "privacy_status": x.get("status", {}).get("privacyStatus", ""),
        "publish_at": x.get("status", {}).get("publishAt", ""),
        "url": "https://www.youtube.com/watch?v=" + x["id"],
    } for x in videos.json().get("items", [])]


def _analytics(params: dict[str, str]) -> dict[str, Any]:
    try:
        return _authorized_request("GET", ANALYTICS_API, params=params).json()
    except httpx.HTTPStatusError as exc:
        # Preserve Google's diagnostic message; a bare HTTP 400 is not actionable.
        detail = exc.response.text[:2000]
        raise RuntimeError(
            f"YouTube Analytics API returned HTTP {exc.response.status_code}: {detail}"
        ) from exc


def sync_channel_learning(days: int = 90, timezone_name: str = "UTC") -> dict[str, Any]:
    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("Choose a valid IANA timezone, for example Europe/Paris.") from exc
    keyring.set_password(SERVICE, "learning_timezone", timezone_name)
    end = datetime.now(timezone.utc).date() - timedelta(days=2)
    start = end - timedelta(days=days - 1)
    daily_report = _analytics({
        "ids": "channel==MINE", "startDate": start.isoformat(), "endDate": end.isoformat(),
        "metrics": "views,estimatedMinutesWatched,averageViewDuration,subscribersGained",
        "dimensions": "day", "sort": "day",
    })
    daily = []
    for row in daily_report.get("rows", []):
        daily.append({"date": row[0], "views": int(row[1]),
                      "watch_minutes": float(row[2]), "average_view_duration": float(row[3]),
                      "subscribers_gained": int(row[4])})
    conn = _db()
    with conn:
        for row in daily:
            conn.execute("INSERT OR REPLACE INTO channel_daily VALUES(?,?,?,?,?)",
                         (row["date"], row["views"], row["watch_minutes"],
                          row["average_view_duration"], row["subscribers_gained"]))
    videos = list_recent_videos(50)
    video_report = _analytics({
        "ids": "channel==MINE", "startDate": start.isoformat(), "endDate": end.isoformat(),
        # The top-videos report supports these four metrics, but requires
        # maxResults (<= 200) together with sort. Omitting maxResults causes
        # Google's "The query is not supported" HTTP 400 response.
        "metrics": "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage",
        "dimensions": "video", "sort": "-views", "maxResults": "200",
    })
    by_id = {}
    for row in video_report.get("rows", []):
        by_id[row[0]] = {"period_views": int(row[1]), "watch_minutes": float(row[2]),
                         "average_view_duration": float(row[3]),
                         "average_view_percentage": float(row[4])}
    today = datetime.now(timezone.utc).date().isoformat()
    for video in videos:
        video.update(by_id.get(video["video_id"], {}))
        published = _parse_utc(video["published_at"]).astimezone(zone)
        age_days = max((datetime.now(zone) - published).total_seconds() / 86400, 1)
        video["published_weekday"] = published.strftime("%A")
        video["published_hour"] = published.hour
        video["views_per_day"] = round(video["views"] / age_days, 2)
        previous = conn.execute(
            "SELECT views,snapshot_date FROM video_snapshots WHERE video_id=? AND snapshot_date<=? ORDER BY snapshot_date DESC LIMIT 1",
            (video["video_id"], (datetime.now(timezone.utc).date() - timedelta(days=6)).isoformat()),
        ).fetchone()
        if previous:
            elapsed = max((datetime.fromisoformat(today).date() -
                           datetime.fromisoformat(previous["snapshot_date"]).date()).days, 1)
            video["views_since_previous_snapshot"] = max(video["views"] - previous["views"], 0)
            video["snapshot_interval_days"] = elapsed
        conn.execute(
            "INSERT OR REPLACE INTO video_snapshots VALUES(?,?,?,?,?,?,?)",
            (video["video_id"], today, video["views"], video["likes"], video["comments"],
             video.get("average_view_duration"), video.get("average_view_percentage")),
        )
    conn.commit()
    eligible = [v for v in videos if v.get("privacy_status") == "public"
                and _parse_utc(v["published_at"]).date() >= start]
    slots: dict[tuple[str, int], list[dict[str, Any]]] = {}
    for video in eligible:
        slots.setdefault((video["published_weekday"], video["published_hour"]), []).append(video)
    recommendations = []
    for (weekday, hour), group in slots.items():
        if len(group) < 3:
            continue
        recommendations.append({
            "weekday": weekday, "hour": hour, "sample_size": len(group),
            "average_views_per_day": round(mean(x["views_per_day"] for x in group), 2),
            "average_view_percentage": round(mean(x["average_view_percentage"] for x in group
                                                   if "average_view_percentage" in x), 2)
                if any("average_view_percentage" in x for x in group) else None,
        })
    recommendations.sort(key=lambda x: (x["average_views_per_day"],
                                         x["average_view_percentage"] or 0), reverse=True)
    conn.close()
    keyring.set_password(SERVICE, "posting_recommendations", json.dumps(recommendations[:10]))
    return {
        "channel": channel_profile(), "period_days": days, "timezone": timezone_name,
        "daily": daily, "videos": videos, "public_video_sample": len(eligible),
        "posting_recommendations": recommendations[:10],
        "learning_status": "historical patterns" if recommendations else
            "collect more published videos; at least three videos in a time slot are required",
        "limitations": "Recommendations compare this channel's historical upload slots and performance. They are correlations, not causal proof or a direct viewer-online heatmap.",
    }


def upload_custom_thumbnail(video_id: str, image_path: str | Path) -> dict[str, Any]:
    """Set a validated custom thumbnail on a video owned by the connected channel."""
    path = Path(image_path)
    if not video_id or not re.fullmatch(r"[A-Za-z0-9_-]{6,20}", video_id):
        raise ValueError("A valid YouTube video ID is required.")
    if not path.is_file() or path.suffix.lower() not in {".png", ".jpg", ".jpeg"}:
        raise ValueError("Choose an existing PNG or JPEG thumbnail.")
    if path.stat().st_size > 2 * 1024 * 1024:
        raise ValueError("YouTube custom thumbnails must be 2 MB or smaller.")
    with Image.open(path) as image:
        expected = "PNG" if path.suffix.lower() == ".png" else "JPEG"
        if image.format != expected or image.width < 640 or image.height < 360:
            raise ValueError("Thumbnail extension/format must match and image must be at least 640x360.")
        if not 1.7 <= image.width / image.height <= 1.8:
            raise ValueError("Thumbnail must use a 16:9 landscape aspect ratio.")
    owned = _authorized_request("GET", DATA_API + "/videos",
                                params={"part": "snippet", "id": video_id}).json().get("items", [])
    if (not owned or owned[0].get("id") != video_id
            or owned[0].get("snippet", {}).get("channelId") != channel_profile()["channel_id"]):
        raise ValueError("Video was not found or does not belong to the connected channel.")
    content_type = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    response = _authorized_request("POST", DATA_API + "/thumbnails/set",
                                   params={"videoId": video_id, "uploadType": "media"},
                                   headers={"Content-Type": content_type}, content=path.read_bytes())
    items = response.json().get("items", [])
    return {"video_id": video_id, "thumbnail_set": True,
            "thumbnail": items[0] if items else {}}

def update_video_metadata(video_id: str, title: str, description: str | None,
                          tags: list[str] | None) -> dict[str, Any]:
    existing = _authorized_request("GET", DATA_API + "/videos",
                                   params={"part": "snippet", "id": video_id}).json().get("items", [])
    if not existing:
        raise ValueError("Video was not found on the connected channel.")
    snippet = existing[0]["snippet"]
    body = {"id": video_id, "snippet": {
        "title": title.strip(), "description": (description if description is not None else snippet.get("description", ""))[:5000],
        "tags": ([x.strip()[:100] for x in tags[:30] if x.strip()] if tags is not None else snippet.get("tags", [])),
        "categoryId": snippet.get("categoryId", "27"),
    }}
    result = _authorized_request("PUT", DATA_API + "/videos",
                                 params={"part": "snippet"}, json=body).json()
    return {"video_id": video_id, "title": result.get("snippet", {}).get("title"),
            "url": "https://www.youtube.com/watch?v=" + video_id}


def sync_thumbnail_reach_reports() -> dict[str, Any]:
    """Create/maintain the daily reach report job and import all available reports."""
    from engine.production import thumbnail_learning

    jobs: list[dict[str, Any]] = []
    page_token = None
    for _ in range(50):
        params = {"pageToken": page_token} if page_token else {}
        payload = _authorized_request(
            "GET", REPORTING_API + "/jobs", params=params).json()
        jobs.extend(payload.get("jobs", []))
        page_token = payload.get("nextPageToken")
        if not page_token:
            break
    else:
        raise RuntimeError("YouTube Reporting API returned too many job pages.")

    job = next((item for item in jobs
                if item.get("reportTypeId") == THUMBNAIL_REACH_REPORT), None)
    created = False
    if not job:
        try:
            response = _authorized_request(
                "POST", REPORTING_API + "/jobs",
                json={"reportTypeId": THUMBNAIL_REACH_REPORT,
                      "name": "Auto Survival Engine - Thumbnail Reach"})
            job = response.json()
            created = True
        except httpx.HTTPStatusError as exc:
            # A concurrent/manual creation can race with our first job listing.
            if exc.response.status_code != 409:
                raise
            refreshed = _authorized_request(
                "GET", REPORTING_API + "/jobs").json().get("jobs", [])
            job = next((item for item in refreshed
                        if item.get("reportTypeId") == THUMBNAIL_REACH_REPORT), None)
            if not job:
                raise

    job_id = job.get("id")
    if not job_id:
        raise RuntimeError("YouTube did not return a reach-report job ID.")

    reports: list[dict[str, Any]] = []
    page_token = None
    for _ in range(50):
        params = {"pageToken": page_token} if page_token else {}
        payload = _authorized_request(
            "GET", f"{REPORTING_API}/jobs/{job_id}/reports",
            params=params).json()
        reports.extend(payload.get("reports", []))
        page_token = payload.get("nextPageToken")
        if not page_token:
            break
    else:
        raise RuntimeError("YouTube Reporting API returned too many report pages.")

    imported_reports = 0
    imported_rows = 0
    skipped_reports = 0
    for report in reports:
        report_id = report.get("id")
        download_url = report.get("downloadUrl")
        if not report_id or not download_url:
            continue
        if thumbnail_learning.has_imported_report(report_id):
            skipped_reports += 1
            continue
        download = _authorized_request(
            "GET", download_url, headers={"Accept-Encoding": "gzip"})
        try:
            csv_text = download.content.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise RuntimeError(f"Reach report {report_id} was not UTF-8 CSV.") from exc
        result = thumbnail_learning.import_reach_csv(csv_text, report_id=report_id)
        if result.get("already_imported"):
            skipped_reports += 1
        else:
            imported_reports += 1
            imported_rows += result.get("imported_rows", 0)

    return {
        "job_id": job_id,
        "report_type": THUMBNAIL_REACH_REPORT,
        "job_created": created,
        "available_reports": len(reports),
        "imported_reports": imported_reports,
        "imported_rows": imported_rows,
        "already_imported_reports": skipped_reports,
        "note": ("YouTube generates these daily reports asynchronously. The first "
                 "report may take up to 48 hours after job creation; an empty report "
                 "list is not an error."),
    }


def learning_worker(stop_event, interval_seconds: int = 24 * 60 * 60) -> None:
    """Refresh channel learning daily while the local studio is running."""
    while not stop_event.wait(interval_seconds):
        try:
            if oauth_status()["connected"]:
                zone = keyring.get_password(SERVICE, "learning_timezone") or "UTC"
                try:
                    sync_channel_learning(90, zone)
                except Exception:
                    logger.exception("Automatic YouTube channel learning sync failed")
                try:
                    sync_thumbnail_reach_reports()
                except Exception:
                    logger.exception("Automatic YouTube thumbnail reach sync failed")
        except Exception:
            logger.exception("Automatic YouTube learning worker failed")


def suggest_next_publish_time(timezone_name: str = "UTC") -> dict[str, Any]:
    try:
        zone = ZoneInfo(timezone_name)
    except ZoneInfoNotFoundError as exc:
        raise ValueError("Choose a valid IANA timezone.") from exc
    raw = keyring.get_password(SERVICE, "posting_recommendations")
    recommendations = json.loads(raw) if raw else []
    if not recommendations:
        raise RuntimeError("Sync channel analytics first. At least three public videos in a repeated upload slot are needed.")
    best = recommendations[0]
    target_weekday = WEEKDAYS.index(best["weekday"])
    now = datetime.now(zone)
    days_ahead = (target_weekday - now.weekday()) % 7
    candidate = (now + timedelta(days=days_ahead)).replace(
        hour=int(best["hour"]), minute=0, second=0, microsecond=0)
    if candidate <= now + timedelta(hours=2):
        candidate += timedelta(days=7)
    return {
        "scheduled_at": candidate.astimezone(timezone.utc).isoformat(),
        "local_time": candidate.isoformat(),
        "timezone": timezone_name,
        "based_on": best,
    }
