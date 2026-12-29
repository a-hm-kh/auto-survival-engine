import json
import pytest
from app import pilot_production


@pytest.mark.asyncio
async def test_production_requires_human_approval(monkeypatch, tmp_path):
    project = "12345678-1234-5678-1234-567812345678"
    monkeypatch.setattr(pilot_production, "_project_dir", lambda _: tmp_path)
    (tmp_path / "pilot-script.json").write_text(json.dumps({
        "status": "draft-needs-human-review", "narration": "Test narration",
        "visual_beats": ["one", "two", "three", "four", "five"],
    }), encoding="utf-8")
    with pytest.raises(pilot_production.PilotProductionError, match="Human approval"):
        await pilot_production.generate_pilot_production(
            {"payload": {"project_id": project}}, lambda _: None, lambda: False)


def test_approve_pilot_script_changes_only_review_state(monkeypatch, tmp_path):
    project = "12345678-1234-5678-1234-567812345678"
    monkeypatch.setattr(pilot_production, "_project_dir", lambda _: tmp_path)
    (tmp_path / "pilot-script.json").write_text(json.dumps({
        "status": "draft-needs-human-review", "narration": "A useful script"
    }), encoding="utf-8")
    result = pilot_production.approve_pilot_script(project)
    assert result["status"] == "approved-for-production"
    assert result["approved_for_production"] is True


def test_production_manifest_reports_missing_artifacts(monkeypatch, tmp_path):
    project = "12345678-1234-5678-1234-567812345678"
    monkeypatch.setattr(pilot_production, "_project_dir", lambda _: tmp_path)
    (tmp_path / "production-manifest.json").write_text(json.dumps({
        "video_file": "missing.mp4", "voiceover_file": "voiceover.mp3"
    }), encoding="utf-8")
    result = pilot_production.read_pilot_production(project)
    assert result["video_available"] is False
    assert result["voiceover_available"] is False
