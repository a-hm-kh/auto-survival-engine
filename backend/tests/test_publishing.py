from pathlib import Path

import pytest

from app import database, publishing


@pytest.fixture
def publishing_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "engine.sqlite3")
    monkeypatch.setattr(publishing, "PROJECTS_DIR", tmp_path / "projects")
    database.initialize_database()
    publishing.initialize_publishing()
    project = database.create_project("Test survival series", "series")
    return tmp_path, project


def _write_short_assets(root: Path, project_id: str, batch: int = 1) -> Path:
    folder = root / "projects" / project_id / "editorial" / f"batch-{batch:02d}"
    folder.mkdir(parents=True)
    (folder / "batch-short.mp4").write_bytes(b"fake-mp4")
    (folder / "short-script.json").write_text('{"title":"Test"}', encoding="utf-8")
    (folder / "video-manifest.json").write_text('{"items":[]}', encoding="utf-8")
    return folder / "batch-short.mp4"


def test_create_short_draft_requires_final_assets_and_persists_metadata(publishing_workspace):
    root, project = publishing_workspace
    with pytest.raises(FileNotFoundError, match="final MP4"):
        publishing.create_draft(project["id"], "short", 1, "A short title", "Description")

    video = _write_short_assets(root, project["id"])
    draft = publishing.create_draft(project["id"], "short", 1, "  A short title  ", " Description ")

    assert draft["status"] == "pending_review"
    assert draft["title"] == "A short title"
    assert draft["description"] == "Description"
    assert draft["content_type"] == "short"
    assert publishing.draft_video_path(draft["id"]) == video.resolve()
    assert publishing.list_drafts()[0]["id"] == draft["id"]


def test_long_draft_uses_long_form_assets(publishing_workspace):
    root, project = publishing_workspace
    folder = root / "projects" / project["id"] / "editorial"
    folder.mkdir(parents=True)
    (folder / "full-film.mp4").write_bytes(b"fake-mp4")
    (folder / "long-script.json").write_text('{"title":"Film"}', encoding="utf-8")
    (folder / "video-manifest.json").write_text('{"items":[]}', encoding="utf-8")

    draft = publishing.create_draft(project["id"], "long", None, "The full film", "")
    assert draft["content_type"] == "long"
    assert draft["batch_number"] is None
    assert publishing.draft_video_path(draft["id"]) == (folder / "full-film.mp4").resolve()


@pytest.mark.parametrize(
    ("content_type", "batch"),
    [("short", None), ("short", 11), ("long", 1), ("other", None)],
)
def test_invalid_content_type_or_batch_is_rejected(publishing_workspace, content_type, batch):
    _, project = publishing_workspace
    with pytest.raises(ValueError):
        publishing.create_draft(project["id"], content_type, batch, "Title", "")


def test_draft_review_is_one_way_and_only_allows_approval_or_rejection(publishing_workspace):
    root, project = publishing_workspace
    _write_short_assets(root, project["id"])
    draft = publishing.create_draft(project["id"], "short", 1, "Title", "")

    approved = publishing.set_draft_status(draft["id"], "approved_for_manual_upload")
    assert approved["status"] == "approved_for_manual_upload"
    assert publishing.set_draft_status(draft["id"], "rejected")["status"] == "approved_for_manual_upload"

    with pytest.raises(ValueError):
        publishing.set_draft_status(draft["id"], "uploaded")


def test_unknown_project_and_invalid_metadata_are_rejected(publishing_workspace):
    _, project = publishing_workspace
    with pytest.raises(LookupError):
        publishing.create_draft("missing", "short", 1, "Title", "")
    with pytest.raises(ValueError):
        publishing.create_draft(project["id"], "short", 1, " ", "")
    with pytest.raises(ValueError):
        publishing.create_draft(project["id"], "short", 1, "x" * 101, "")

from datetime import datetime, timedelta
from zoneinfo import ZoneInfo


def test_schedule_is_timezone_aware_and_appears_in_calendar(publishing_workspace):
    root, project = publishing_workspace
    _write_short_assets(root, project["id"])
    draft = publishing.create_draft(project["id"], "short", 1, "Calendar item", "")
    local_time = datetime.now(ZoneInfo("Europe/Paris")) + timedelta(days=2)
    scheduled = publishing.schedule_draft(draft["id"], local_time.isoformat(), "Europe/Paris")

    assert scheduled["schedule_timezone"] == "Europe/Paris"
    assert scheduled["scheduled_at"].endswith("+00:00")
    calendar = publishing.list_calendar_items()
    assert [item["id"] for item in calendar] == [draft["id"]]


def test_schedule_can_be_changed_and_removed(publishing_workspace):
    root, project = publishing_workspace
    _write_short_assets(root, project["id"])
    draft = publishing.create_draft(project["id"], "short", 1, "Calendar item", "")
    first = datetime.now(ZoneInfo("UTC")) + timedelta(days=1)
    second = datetime.now(ZoneInfo("UTC")) + timedelta(days=3)

    publishing.schedule_draft(draft["id"], first.isoformat(), "UTC")
    changed = publishing.schedule_draft(draft["id"], second.isoformat(), "UTC")
    assert changed["scheduled_at"] == second.isoformat()
    cleared = publishing.unschedule_draft(draft["id"])
    assert cleared["scheduled_at"] is None
    assert cleared["schedule_timezone"] is None
    assert publishing.list_calendar_items() == []


@pytest.mark.parametrize(
    ("scheduled_at", "timezone_name"),
    [
        ("2035-01-01T10:00:00", "UTC"),
        ("not-a-date", "UTC"),
        ("2020-01-01T10:00:00+00:00", "UTC"),
        ("2035-01-01T10:00:00+00:00", "Not/A_Real_Zone"),
        ("2035-01-01T10:00:00+03:00", "Europe/Paris"),
    ],
)
def test_invalid_or_inconsistent_schedule_is_rejected(publishing_workspace, scheduled_at, timezone_name):
    root, project = publishing_workspace
    _write_short_assets(root, project["id"])
    draft = publishing.create_draft(project["id"], "short", 1, "Calendar item", "")
    with pytest.raises(ValueError):
        publishing.schedule_draft(draft["id"], scheduled_at, timezone_name)


def test_rejected_draft_cannot_be_scheduled(publishing_workspace):
    root, project = publishing_workspace
    _write_short_assets(root, project["id"])
    draft = publishing.create_draft(project["id"], "short", 1, "Rejected", "")
    publishing.set_draft_status(draft["id"], "rejected")
    local_time = datetime.now(ZoneInfo("UTC")) + timedelta(days=1)
    with pytest.raises(ValueError, match="Rejected drafts"):
        publishing.schedule_draft(draft["id"], local_time.isoformat(), "UTC")


def test_publishing_schema_migration_is_idempotent(publishing_workspace):
    publishing.initialize_publishing()
    publishing.initialize_publishing()
    with database.connect() as connection:
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(publishing_drafts)")}
    assert {"scheduled_at", "schedule_timezone"}.issubset(columns)

def test_rejecting_scheduled_draft_clears_its_calendar_entry(publishing_workspace):
    root, project = publishing_workspace
    _write_short_assets(root, project["id"])
    draft = publishing.create_draft(project["id"], "short", 1, "Reject this", "")
    local_time = datetime.now(ZoneInfo("UTC")) + timedelta(days=1)
    publishing.schedule_draft(draft["id"], local_time.isoformat(), "UTC")

    rejected = publishing.set_draft_status(draft["id"], "rejected")
    assert rejected["scheduled_at"] is None
    assert rejected["schedule_timezone"] is None
    assert publishing.list_calendar_items() == []
