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


@pytest.mark.asyncio
async def test_production_builds_images_voice_mix_and_video(monkeypatch, tmp_path):
    project = "12345678-1234-5678-1234-567812345678"
    monkeypatch.setattr(pilot_production, "_project_dir", lambda _: tmp_path)
    (tmp_path / "pilot-script.json").write_text(json.dumps({
        "status": "approved-for-production", "title": "Pilot",
        "content_format": "short", "narration": "A complete narration for the pilot.",
        "visual_beats": [f"Beat {i}" for i in range(5)],
    }), encoding="utf-8")
    monkeypatch.setattr(pilot_production.image_generation, "image_is_configured", lambda: True)
    async def fake_image(prompt):
        return b"\\x89PNG\\r\\n\\x1a\\n" + b"fake-png"
    monkeypatch.setattr(pilot_production.image_generation, "_generate_image", fake_image)
    monkeypatch.setattr(pilot_production.shutil, "which", lambda _: "ffmpeg")
    class FakeCommunicate:
        def __init__(self, *args, **kwargs):
            pass
        async def save(self, path):
            from pathlib import Path
            Path(path).write_bytes(b"fake-mp3")
    monkeypatch.setattr(pilot_production.edge_tts, "Communicate", FakeCommunicate)
    monkeypatch.setattr(pilot_production.sound_effects, "_probe_duration", lambda _: 12.0)
    def fake_effects(path, duration, profile, seed):
        path.write_bytes(b"wav")
    monkeypatch.setattr(pilot_production.sound_effects, "_write_effect_track", fake_effects)
    def fake_mix(voice, output, effects, voice_gain, effects_gain):
        output.write_bytes(b"mixed")
        return {"voice_gain": voice_gain, "effects_gain": effects_gain, "ducking": True}
    monkeypatch.setattr(pilot_production.sound_effects, "_mix_day", fake_mix)
    def fake_render(images, audio, output, subtitles, narration, width, height):
        output.write_bytes(b"mp4")
        subtitles.write_text("1\\n00:00:00,000 --> 00:00:12,000\\nCaption", encoding="utf-8")
        return {"duration_seconds": 12, "resolution": f"{width}x{height}"}
    monkeypatch.setattr(pilot_production, "_render_slideshow", fake_render)
    progress = []
    await pilot_production.generate_pilot_production(
        {"payload": {"project_id": project}}, progress.append, lambda: False)
    manifest = json.loads((tmp_path / "production-manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "rendered-needs-review"
    assert manifest["scene_count"] == 5
    assert manifest["audio_mix"]["ducking"] is True
    assert (tmp_path / "pilot-short.mp4").is_file()
    assert progress[-1] == 95
