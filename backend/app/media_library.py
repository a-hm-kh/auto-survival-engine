from __future__ import annotations

import hashlib
import mimetypes
import re
from datetime import datetime, timezone
from pathlib import Path

from app import database

PROJECTS_DIR = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects"
ALLOWED_EXTENSIONS = {
    ".png": "image", ".jpg": "image", ".jpeg": "image", ".webp": "image",
    ".mp4": "video", ".mp3": "audio", ".wav": "audio",
}
ASSET_ID_PATTERN = re.compile(r"^[a-f0-9]{64}$")
BATCH_PATTERN = re.compile(r"^batch-(\d{2})$", re.IGNORECASE)
DAY_PATTERN = re.compile(r"day-(\d{3})", re.IGNORECASE)


def _asset_id(relative_path: str) -> str:
    return hashlib.sha256(relative_path.encode("utf-8")).hexdigest()


def _project_titles() -> dict[str, str]:
    return {item["id"]: item["title"] for item in database.fetch_projects(limit=500)}


def scan_assets(project_id: str | None = None, kind: str = "all", limit: int = 500) -> dict:
    if kind not in {"all", "image", "audio", "video"}:
        raise ValueError("kind must be all, image, audio, or video")
    if limit < 1 or limit > 500:
        raise ValueError("limit must be between 1 and 500")
    root = PROJECTS_DIR.resolve()
    if not root.exists():
        return {"items": [], "total": 0, "counts": {"image": 0, "audio": 0, "video": 0}}
    titles = _project_titles()
    assets: list[dict] = []
    counts = {"image": 0, "audio": 0, "video": 0}
    for candidate in root.rglob("*"):
        if not candidate.is_file():
            continue
        try:
            path = candidate.resolve(strict=True)
            relative = path.relative_to(root).as_posix()
        except (OSError, ValueError):
            continue
        extension = path.suffix.lower()
        asset_kind = ALLOWED_EXTENSIONS.get(extension)
        if asset_kind is None:
            continue
        parts = Path(relative).parts
        if not parts:
            continue
        current_project_id = parts[0]
        if project_id and current_project_id != project_id:
            continue
        if current_project_id not in titles:
            continue
        counts[asset_kind] += 1
        batch_number = None
        day_number = None
        for part in parts[1:]:
            batch_match = BATCH_PATTERN.match(part)
            if batch_match:
                batch_number = int(batch_match.group(1))
            day_match = DAY_PATTERN.search(part)
            if day_match:
                day_number = int(day_match.group(1))
        stat = path.stat()
        if stat.st_size <= 0:
            continue
        assets.append({
            "id": _asset_id(relative),
            "project_id": current_project_id,
            "project_title": titles[current_project_id],
            "name": path.name,
            "relative_path": relative,
            "kind": asset_kind,
            "extension": extension.lstrip("."),
            "size_bytes": stat.st_size,
            "modified_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).isoformat(),
            "batch_number": batch_number,
            "day_number": day_number,
            "file_url": f"/api/media/{_asset_id(relative)}/file",
            "content_type": mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        })
    assets.sort(key=lambda item: (item["modified_at"], item["name"]), reverse=True)
    filtered = [item for item in assets if kind == "all" or item["kind"] == kind]
    return {"items": filtered[:limit], "total": len(filtered), "counts": counts}


def get_asset_path(asset_id: str) -> Path | None:
    if not ASSET_ID_PATTERN.fullmatch(asset_id):
        return None
    root = PROJECTS_DIR.resolve()
    if not root.exists():
        return None
    for candidate in root.rglob("*"):
        if not candidate.is_file():
            continue
        try:
            path = candidate.resolve(strict=True)
            relative = path.relative_to(root).as_posix()
        except (OSError, ValueError):
            continue
        if path.suffix.lower() not in ALLOWED_EXTENSIONS or path.stat().st_size <= 0:
            continue
        if _asset_id(relative) == asset_id:
            return path
    return None
