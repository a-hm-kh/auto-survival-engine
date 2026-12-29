from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app import database

PROJECTS_DIR = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects"


def initialize_publishing() -> None:
    with database.connect() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS publishing_drafts (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES content_projects(id) ON DELETE CASCADE,
                content_type TEXT NOT NULL CHECK(content_type IN ('short', 'long')),
                batch_number INTEGER,
                title TEXT NOT NULL,
                description TEXT NOT NULL,
                video_path TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending_review'
                    CHECK(status IN ('pending_review', 'approved_for_manual_upload', 'rejected')),
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                CHECK((content_type = 'short' AND batch_number BETWEEN 1 AND 10)
                   OR (content_type = 'long' AND batch_number IS NULL))
            )
            """
        )
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(publishing_drafts)")}
        if "scheduled_at" not in columns:
            connection.execute("ALTER TABLE publishing_drafts ADD COLUMN scheduled_at TEXT")
        if "schedule_timezone" not in columns:
            connection.execute("ALTER TABLE publishing_drafts ADD COLUMN schedule_timezone TEXT")
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_publishing_drafts_created "
            "ON publishing_drafts(created_at DESC)"
        )
        connection.execute(
            "CREATE INDEX IF NOT EXISTS idx_publishing_drafts_scheduled "
            "ON publishing_drafts(scheduled_at)"
        )


def _project_exists(project_id: str) -> bool:
    with database.connect() as connection:
        return connection.execute(
            "SELECT 1 FROM content_projects WHERE id=?", (project_id,)
        ).fetchone() is not None


def create_draft(project_id: str, content_type: str, batch_number: int | None,
                 title: str, description: str) -> dict:
    if content_type not in {"short", "long"}:
        raise ValueError("content_type must be short or long")
    if content_type == "short" and (batch_number is None or not 1 <= batch_number <= 10):
        raise ValueError("Short drafts require a batch number from 1 to 10")
    if content_type == "long" and batch_number is not None:
        raise ValueError("Long-form drafts do not use a batch number")
    if not title.strip() or len(title) > 100:
        raise ValueError("Title must contain 1–100 characters")
    if len(description) > 5000:
        raise ValueError("Description must not exceed 5000 characters")
    if not _project_exists(project_id):
        raise LookupError("Project not found")

    folder = PROJECTS_DIR / project_id / "editorial"
    if content_type == "short":
        folder = folder / f"batch-{batch_number:02d}"
        video_path = folder / "batch-short.mp4"
        script_path = folder / "short-script.json"
        manifest_path = folder / "video-manifest.json"
    else:
        video_path = folder / "full-film.mp4"
        script_path = folder / "long-script.json"
        manifest_path = folder / "video-manifest.json"
    if not video_path.is_file() or video_path.stat().st_size == 0:
        raise FileNotFoundError("The final MP4 has not been assembled yet")
    if not script_path.is_file() or not manifest_path.is_file():
        raise FileNotFoundError("The approved editorial script and video manifest are required")

    draft_id = str(uuid4())
    with database.connect() as connection:
        connection.execute(
            """INSERT INTO publishing_drafts
            (id, project_id, content_type, batch_number, title, description, video_path)
            VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (draft_id, project_id, content_type, batch_number, title.strip(),
             description.strip(), str(video_path.resolve())),
        )
    return get_draft(draft_id)


def get_draft(draft_id: str) -> dict | None:
    with database.connect() as connection:
        row = connection.execute(
            """SELECT id, project_id, content_type, batch_number, title, description,
            status, scheduled_at, schedule_timezone, created_at, updated_at FROM publishing_drafts WHERE id=?""",
            (draft_id,),
        ).fetchone()
    return dict(row) if row else None


def list_drafts(limit: int = 50) -> list[dict]:
    with database.connect() as connection:
        rows = connection.execute(
            """SELECT id, project_id, content_type, batch_number, title, description,
            status, scheduled_at, schedule_timezone, created_at, updated_at FROM publishing_drafts
            ORDER BY created_at DESC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]


def set_draft_status(draft_id: str, status: str) -> dict | None:
    if status not in {"approved_for_manual_upload", "rejected"}:
        raise ValueError("Only approval or rejection is allowed")
    with database.connect() as connection:
        connection.execute(
            """UPDATE publishing_drafts
            SET status=?, scheduled_at=CASE WHEN ?='rejected' THEN NULL ELSE scheduled_at END,
                schedule_timezone=CASE WHEN ?='rejected' THEN NULL ELSE schedule_timezone END,
                updated_at=CURRENT_TIMESTAMP
            WHERE id=? AND status='pending_review'""",
            (status, status, status, draft_id),
        )
    return get_draft(draft_id)


def draft_video_path(draft_id: str) -> Path | None:
    with database.connect() as connection:
        row = connection.execute(
            "SELECT video_path FROM publishing_drafts WHERE id=?", (draft_id,)
        ).fetchone()
    if not row:
        return None
    path = Path(row["video_path"]).resolve()
    root = PROJECTS_DIR.resolve()
    if root not in path.parents or path.suffix.lower() != ".mp4":
        raise ValueError("Stored video path is outside the project media directory")
    return path

def schedule_draft(draft_id: str, scheduled_at: str, timezone_name: str) -> dict | None:
    try:
        zone = ZoneInfo(timezone_name)
    except (ZoneInfoNotFoundError, ValueError) as exc:
        raise ValueError("A valid IANA timezone is required") from exc
    try:
        local_value = datetime.fromisoformat(scheduled_at)
    except (TypeError, ValueError) as exc:
        raise ValueError("scheduled_at must be a valid ISO-8601 datetime") from exc
    if local_value.tzinfo is None or local_value.utcoffset() is None:
        raise ValueError("scheduled_at must include a UTC offset")
    utc_value = local_value.astimezone(timezone.utc)
    if utc_value <= datetime.now(timezone.utc):
        raise ValueError("Scheduled time must be in the future")
    if local_value.astimezone(zone).utcoffset() != local_value.utcoffset():
        raise ValueError("The datetime offset does not match the selected timezone")
    with database.connect() as connection:
        row = connection.execute(
            "SELECT status FROM publishing_drafts WHERE id=?", (draft_id,)
        ).fetchone()
        if row is None:
            return None
        if row["status"] == "rejected":
            raise ValueError("Rejected drafts cannot be scheduled")
        connection.execute(
            """UPDATE publishing_drafts
            SET scheduled_at=?, schedule_timezone=?, updated_at=CURRENT_TIMESTAMP
            WHERE id=?""",
            (utc_value.isoformat(), timezone_name, draft_id),
        )
    return get_draft(draft_id)


def unschedule_draft(draft_id: str) -> dict | None:
    with database.connect() as connection:
        row = connection.execute(
            "SELECT status FROM publishing_drafts WHERE id=?", (draft_id,)
        ).fetchone()
        if row is None:
            return None
        connection.execute(
            """UPDATE publishing_drafts
            SET scheduled_at=NULL, schedule_timezone=NULL, updated_at=CURRENT_TIMESTAMP
            WHERE id=?""",
            (draft_id,),
        )
    return get_draft(draft_id)


def list_calendar_items(limit: int = 200) -> list[dict]:
    with database.connect() as connection:
        rows = connection.execute(
            """SELECT id, project_id, content_type, batch_number, title, description,
            status, scheduled_at, schedule_timezone, created_at, updated_at
            FROM publishing_drafts
            WHERE scheduled_at IS NOT NULL AND status != 'rejected'
            ORDER BY scheduled_at ASC LIMIT ?""",
            (limit,),
        ).fetchall()
    return [dict(row) for row in rows]
