from pathlib import Path

import pytest

from app import database, media_library


@pytest.fixture
def media_workspace(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "engine.sqlite3")
    monkeypatch.setattr(media_library, "PROJECTS_DIR", tmp_path / "projects")
    database.initialize_database()
    project = database.create_project("Media test project", "series")
    return tmp_path, project


def _write_asset(root: Path, project_id: str, relative: str, data: bytes = b"media-bytes") -> Path:
    path = root / "projects" / project_id / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def test_scan_indexes_supported_media_with_project_and_batch_metadata(media_workspace):
    root, project = media_workspace
    image = _write_asset(root, project["id"], "batch-03/images/day-007-shot-01.png")
    _write_asset(root, project["id"], "batch-03/voice/day-007.mp3")
    _write_asset(root, project["id"], "editorial/full-film.mp4")
    _write_asset(root, project["id"], "editorial/long-script.json")

    result = media_library.scan_assets()
    assert result["total"] == 3
    assert result["counts"] == {"image": 1, "audio": 1, "video": 1}
    image_item = next(item for item in result["items"] if item["kind"] == "image")
    assert image_item["project_title"] == "Media test project"
    assert image_item["batch_number"] == 3
    assert image_item["day_number"] == 7
    assert image_item["relative_path"].endswith("day-007-shot-01.png")
    assert not str(image) in image_item["relative_path"]


def test_scan_filters_by_project_kind_and_limit(media_workspace):
    root, project = media_workspace
    other = database.create_project("Second project", "short")
    _write_asset(root, project["id"], "a.png")
    _write_asset(root, project["id"], "b.mp4")
    _write_asset(root, other["id"], "c.jpg")

    images = media_library.scan_assets(kind="image")
    assert images["total"] == 2
    assert len(images["items"]) == 2
    videos = media_library.scan_assets(project_id=project["id"], kind="video")
    assert videos["total"] == 1
    assert videos["items"][0]["project_id"] == project["id"]
    limited = media_library.scan_assets(limit=1)
    assert len(limited["items"]) == 1
    assert limited["total"] == 3


def test_media_file_lookup_only_returns_indexed_assets(media_workspace):
    root, project = media_workspace
    path = _write_asset(root, project["id"], "batch-01/images/day-001-shot-01.webp")
    item = media_library.scan_assets()["items"][0]
    assert media_library.get_asset_path(item["id"]) == path.resolve()
    assert media_library.get_asset_path("../outside") is None
    assert media_library.get_asset_path("0" * 64) is None


def test_media_library_skips_symlinks_outside_projects_root(media_workspace):
    root, project = media_workspace
    outside = root / "outside.mp4"
    outside.write_bytes(b"private")
    link = root / "projects" / project["id"] / "outside.mp4"
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        link.symlink_to(outside)
    except (OSError, NotImplementedError):
        pytest.skip("Symlinks are unavailable in this environment")
    assert media_library.scan_assets()["total"] == 0


@pytest.mark.parametrize("kind", ["documents", "thumbnail", ""])
def test_invalid_media_filter_is_rejected(media_workspace, kind):
    with pytest.raises(ValueError):
        media_library.scan_assets(kind=kind)


def test_empty_project_folder_returns_empty_library(media_workspace):
    result = media_library.scan_assets()
    assert result["items"] == []
    assert result["total"] == 0
    assert result["counts"] == {"image": 0, "audio": 0, "video": 0}

def test_zero_byte_media_is_not_indexed_or_served(media_workspace):
    root, project = media_workspace
    empty = _write_asset(root, project["id"], "batch-01/images/partial.png", b"")
    assert media_library.scan_assets()["total"] == 0
    assert media_library.get_asset_path(media_library._asset_id("".join(empty.relative_to(root / "projects").parts))) is None
