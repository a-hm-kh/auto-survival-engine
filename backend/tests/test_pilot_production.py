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
        return b"\x89PNG\r\n\x1a\n" + b"fake-png"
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
    def fake_effects(path, narration, descriptions, duration, seed):
        path.write_bytes(b"wav")
        return {"mode": "scene-specific-procedural-ambience", "scene_profiles": ["wind"] * len(descriptions)}
    monkeypatch.setattr(pilot_production.sound_effects, "_write_scene_effect_track", fake_effects)
    def fake_mix(voice, output, effects, voice_gain, effects_gain):
        output.write_bytes(b"mixed")
        return {"voice_gain": voice_gain, "effects_gain": effects_gain, "ducking": True}
    monkeypatch.setattr(pilot_production.sound_effects, "_mix_day", fake_mix)
    def fake_render(images, audio, output, subtitles, narration, width, height, scene_directions=None):
        output.write_bytes(b"mp4")
        subtitles.write_text("1\n00:00:00,000 --> 00:00:12,000\nCaption", encoding="utf-8")
        return {"duration_seconds": 12, "resolution": f"{width}x{height}"}
    monkeypatch.setattr(pilot_production, "_render_slideshow", fake_render)
    progress = []
    await pilot_production.generate_pilot_production(
        {"payload": {"project_id": project}}, progress.append, lambda: False)
    manifest = json.loads((tmp_path / "production-manifest.json").read_text(encoding="utf-8"))
    assert manifest["status"] == "rendered-needs-review"
    assert manifest["scene_count"] == 5
    assert manifest["visual_direction"]["scene_count"] == 5
    assert (tmp_path / "visual-direction.json").is_file()
    assert manifest["visual_direction"]["scenes"][0]["prompt"]\n    assert manifest["render"]["resolution"] == "720x1280"
    assert manifest["audio_mix"]["ducking"] is True
    assert (tmp_path / "pilot-short.mp4").is_file()
    assert progress[-1] == 95


def test_scene_narration_groups_cover_sentences_in_order():
    from app.editorial_video import _scene_narration_groups
    narration = "First sentence. Second sentence has more words. Third sentence. Fourth sentence is longer still."
    groups = _scene_narration_groups(narration, 2)
    assert len(groups) == 2
    assert groups[0] == "First sentence. Second sentence has more words."
    assert groups[1] == "Third sentence. Fourth sentence is longer still."


def test_scene_durations_follow_narration_word_weights():
    from app.editorial_video import _scene_durations
    groups, durations = _scene_durations(
        "One. Two three four five six. Seven eight nine ten eleven twelve thirteen fourteen.",
        3, 20.0)
    assert len(groups) == len(durations) == 3
    assert sum(durations) == pytest.approx(20.0)
    assert durations[2] > durations[0]


def test_scene_aligned_srt_uses_exact_scene_intervals(tmp_path):
    from app.editorial_video import _write_scene_aligned_srt
    target = tmp_path / "captions.srt"
    _write_scene_aligned_srt(target, ["Opening scene.", "Closing scene."], [2.5, 3.5])
    content = target.read_text(encoding="utf-8-sig")
    assert "00:00:00,000 --> 00:00:02,500" in content
    assert "00:00:02,500 --> 00:00:06,000" in content
    assert content.index("Opening scene.") < content.index("Closing scene.")


def test_renderer_builds_alternating_camera_motion_and_scene_specific_inputs(monkeypatch, tmp_path):
    from app import editorial_video
    monkeypatch.setattr(editorial_video.shutil, "which", lambda _: "ffmpeg")
    monkeypatch.setattr(editorial_video, "_probe_duration", lambda _: 10.0)
    commands = []
    def fake_run(command, **kwargs):
        commands.append(command)
        from types import SimpleNamespace
        if "-filter_complex" in command:
            from pathlib import Path
            Path(command[-1]).write_bytes(b"fake-mp4")
        return SimpleNamespace(stdout=json.dumps({
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 720, "height": 1280},
                {"codec_type": "audio", "codec_name": "aac"}
            ],
            "format": {"duration": "10.0"}
        }))
    monkeypatch.setattr(editorial_video.subprocess, "run", fake_run)
    images = [tmp_path / f"scene-{i}.png" for i in range(3)]
    audio = tmp_path / "voice.mp3"
    output = tmp_path / "out.mp4"
    subtitles = tmp_path / "out.srt"
    result = editorial_video._render_slideshow(
        images, audio, output, subtitles,
        "Opening. Middle sentence has more words. Final scene.", 720, 1280)
    assert result["image_count"] == 3
    assert len(result["scene_timing"]) == 3
    filter_graph = commands[0][commands[0].index("-filter_complex") + 1]
    assert "slow-left-to-right-push" in [item["camera_motion"] for item in result["scene_timing"]]
    assert "zoompan" in filter_graph
    assert filter_graph.count("zoompan") == 3
    assert output.name in commands[0][-1]


def test_render_preflight_requires_video_audio_and_expected_geometry(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app import editorial_video
    video = tmp_path / "pilot.mp4"
    video.write_bytes(b"mp4")
    monkeypatch.setattr(editorial_video.shutil, "which", lambda _: "ffprobe")
    metadata = {
        "streams": [
            {"codec_type": "video", "codec_name": "h264", "width": 720, "height": 1280},
            {"codec_type": "audio", "codec_name": "aac"}
        ],
        "format": {"duration": "12.2"}
    }
    monkeypatch.setattr(editorial_video.subprocess, "run",
                        lambda *args, **kwargs: SimpleNamespace(stdout=json.dumps(metadata)))
    result = editorial_video._validate_rendered_output(video, 720, 1280, 12.0)
    assert result["verified"] is True
    assert result["has_audio"] is True
    assert result["video_codec"] == "h264"


def test_render_preflight_rejects_missing_audio(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app import editorial_video
    video = tmp_path / "pilot.mp4"
    video.write_bytes(b"mp4")
    monkeypatch.setattr(editorial_video.shutil, "which", lambda _: "ffprobe")
    metadata = {
        "streams": [{"codec_type": "video", "width": 720, "height": 1280}],
        "format": {"duration": "12.0"}
    }
    monkeypatch.setattr(editorial_video.subprocess, "run",
                        lambda *args, **kwargs: SimpleNamespace(stdout=json.dumps(metadata)))
    with pytest.raises(editorial_video.EditorialVideoError, match="both video and audio"):
        editorial_video._validate_rendered_output(video, 720, 1280, 12.0)


def test_render_preflight_rejects_wrong_resolution(tmp_path, monkeypatch):
    from types import SimpleNamespace
    from app import editorial_video
    video = tmp_path / "pilot.mp4"
    video.write_bytes(b"mp4")
    monkeypatch.setattr(editorial_video.shutil, "which", lambda _: "ffprobe")
    metadata = {
        "streams": [
            {"codec_type": "video", "width": 1280, "height": 720},
            {"codec_type": "audio"}
        ],
        "format": {"duration": "12.0"}
    }
    monkeypatch.setattr(editorial_video.subprocess, "run",
                        lambda *args, **kwargs: SimpleNamespace(stdout=json.dumps(metadata)))
    with pytest.raises(editorial_video.EditorialVideoError, match="expected 720x1280"):
        editorial_video._validate_rendered_output(video, 720, 1280, 12.0)


def test_scene_effect_track_uses_scene_specific_profiles(tmp_path):
    from app import sound_effects
    path = tmp_path / "scenes.wav"
    result = sound_effects._write_scene_effect_track(
        path,
        "Rain begins. A fire burns nearby. Water flows through the valley.",
        ["heavy rain storm", "campfire flame", "river water"],
        9.0,
        1234,
    )
    assert result["scene_count"] == 3
    assert result["scene_profiles"] == ["rain", "fire", "water"]
    import wave
    with wave.open(str(path), "rb") as wav:
        assert wav.getnchannels() == 1
        assert wav.getframerate() == sound_effects.SAMPLE_RATE
        assert wav.getnframes() == 9 * sound_effects.SAMPLE_RATE


def test_scene_effect_track_rejects_empty_scene_list(tmp_path):
    from app import sound_effects
    with pytest.raises(sound_effects.SoundEffectsError, match="needs scenes"):
        sound_effects._write_scene_effect_track(
            tmp_path / "empty.wav", "Narration.", [], 5.0, 7
        )


def test_scene_groups_split_long_single_sentence_across_all_visual_beats():
    from app.editorial_video import _scene_narration_groups
    narration = "A single but sufficiently detailed sentence describes five distinct visual moments in sequence"
    groups = _scene_narration_groups(narration, 5)
    assert len(groups) == 5
    assert " ".join(groups).split() == narration.split()
    assert all(groups)


def test_renderer_uses_requested_scene_camera_moves(monkeypatch, tmp_path):
    from app import editorial_video
    monkeypatch.setattr(editorial_video.shutil, "which", lambda _: "ffmpeg")
    monkeypatch.setattr(editorial_video, "_probe_duration", lambda _: 9.0)
    commands = []
    def fake_run(command, **kwargs):
        commands.append(command)
        from pathlib import Path
        from types import SimpleNamespace
        if "-filter_complex" in command:
            Path(command[-1]).write_bytes(b"mock-video")
        return SimpleNamespace(stdout=json.dumps({
            "streams": [
                {"codec_type": "video", "codec_name": "h264", "width": 720, "height": 1280},
                {"codec_type": "audio", "codec_name": "aac"}
            ],
            "format": {"duration": "9.0"}
        }))
    monkeypatch.setattr(editorial_video.subprocess, "run", fake_run)
    directions = [
        {"camera_movement": "slow push-in"},
        {"camera_movement": "gentle lateral drift"},
        {"camera_movement": "slow pull-back"},
    ]
    result = editorial_video._render_slideshow(
        [tmp_path / "a.png", tmp_path / "b.png", tmp_path / "c.png"],
        tmp_path / "voice.mp3", tmp_path / "out.mp4", tmp_path / "out.srt",
        "First scene. Second scene. Third scene.", 720, 1280, directions
    )
    assert [scene["camera_motion"] for scene in result["scene_timing"]] == [
        "slow-push-in", "gentle-lateral-drift", "slow-pull-back"
    ]
    graph = commands[0][commands[0].index("-filter_complex") + 1]
    assert "max(1.0,1.06-on*0.00055)" in graph
    assert graph.count("zoompan") == 3
