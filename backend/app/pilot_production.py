from __future__ import annotations

import asyncio
import hashlib
import json
import shutil
from pathlib import Path
from typing import Any
from uuid import UUID

import edge_tts

from app import image_generation, sound_effects, visual_direction
from app.editorial_video import _render_slideshow


class PilotProductionError(RuntimeError):
    pass


def _project_dir(project_id: str) -> Path:
    try:
        UUID(project_id)
    except (ValueError, TypeError, AttributeError) as exc:
        raise PilotProductionError("Invalid project identifier.") from exc
    return Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "pilot"


def approve_pilot_script(project_id: str) -> dict[str, Any]:
    path = _project_dir(project_id) / "pilot-script.json"
    if not path.is_file():
        raise PilotProductionError("Generate a pilot script before approving it.")
    try:
        script = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PilotProductionError(f"Could not read pilot script: {exc}") from exc
    if not isinstance(script, dict) or not str(script.get("narration", "")).strip():
        raise PilotProductionError("Pilot script is incomplete.")
    if script.get("status") not in {"draft-needs-human-review", "approved-for-production"}:
        raise PilotProductionError("Pilot script is not in a reviewable state.")
    script["status"] = "approved-for-production"
    script["approved_for_production"] = True
    path.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    return script


def read_pilot_production(project_id: str) -> dict[str, Any] | None:
    path = _project_dir(project_id) / "production-manifest.json"
    if not path.is_file():
        return None
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PilotProductionError(f"Could not read production manifest: {exc}") from exc
    if not isinstance(manifest, dict):
        return None
    directory = path.parent
    for field in ("voiceover_file", "mixed_audio_file", "video_file", "subtitle_file"):
        filename = manifest.get(field)
        manifest[field.replace("_file", "_available")] = bool(
            isinstance(filename, str) and Path(filename).name == filename
            and (directory / filename).is_file()
        )
    return manifest


async def generate_pilot_production(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    if not isinstance(project_id, str):
        raise PilotProductionError("Job payload must contain project_id.")
    directory = _project_dir(project_id)
    script_path = directory / "pilot-script.json"
    if not script_path.is_file():
        raise PilotProductionError("Generate a pilot script first.")
    try:
        script = json.loads(script_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        raise PilotProductionError(f"Could not read pilot script: {exc}") from exc
    if script.get("status") != "approved-for-production":
        raise PilotProductionError("Human approval is required before production.")
    narration = str(script.get("narration") or "").strip()
    beats = script.get("visual_beats")
    if not narration or not isinstance(beats, list) or not 5 <= len(beats) <= 10:
        raise PilotProductionError("Approved script must contain narration and 5-10 visual beats.")
    if not image_generation.image_is_configured():
        raise PilotProductionError("Configure ASE_IMAGE_MODEL and ASE_IMAGE_API_KEY before production.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise PilotProductionError("Install FFmpeg and FFprobe and add their bin folder to PATH.")
    if cancelled():
        return

    directory.mkdir(parents=True, exist_ok=True)
    scene_dir = directory / "scenes"
    scene_dir.mkdir(parents=True, exist_ok=True)
    source_hash = hashlib.sha256(
        json.dumps({"narration": narration, "beats": beats, "format": script.get("content_format")},
                   ensure_ascii=False, sort_keys=True).encode("utf-8")
    ).hexdigest()
    report_progress(5)
    direction = visual_direction.build_visual_direction(beats, str(script.get("title") or ""))
    direction_path = directory / "visual-direction.json"
    direction_path.write_text(json.dumps(direction, ensure_ascii=False, indent=2), encoding="utf-8")
    image_files: list[Path] = []
    for index, scene in enumerate(direction["scenes"], start=1):
        if cancelled():
            return
        prompt = "Create one original cinematic YouTube storyboard image. " + scene["prompt"]
        image_bytes = await image_generation._generate_image(prompt)
        if not (image_bytes.startswith(b"\x89PNG\r\n\x1a\n") or image_bytes.startswith(b"\xff\xd8\xff")):
            raise PilotProductionError(f"Image provider returned an unsupported image for scene {index}.")
        suffix = ".png" if image_bytes.startswith(b"\x89PNG\r\n\x1a\n") else ".jpg"
        image_path = scene_dir / f"scene-{index:02d}{suffix}"
        image_path.write_bytes(image_bytes)
        image_files.append(image_path)
        report_progress(5 + int(index / len(beats) * 35))
        await asyncio.sleep(0)

    if cancelled():
        return
    voice_path = directory / "voiceover.mp3"
    from app.voiceover import VOICE
    communicate = edge_tts.Communicate(narration, VOICE, rate="+0%", pitch="+0Hz")
    try:
        await communicate.save(str(voice_path))
    except Exception as exc:
        raise PilotProductionError(f"Voiceover generation failed: {type(exc).__name__}: {exc}") from exc
    if not voice_path.is_file() or voice_path.stat().st_size == 0:
        raise PilotProductionError("Voice provider returned an empty audio file.")
    report_progress(50)
    if cancelled():
        return

    duration = await asyncio.to_thread(sound_effects._probe_duration, voice_path)
    effects_path = directory / "soundscape.wav"
    mixed_path = directory / "mixed-audio.mp3"
    sound_design = await asyncio.to_thread(
        sound_effects._write_scene_effect_track, effects_path, narration,
        [str(beat) for beat in beats], duration, int(source_hash[:8], 16)
    )
    mix = await asyncio.to_thread(sound_effects._mix_day, voice_path, mixed_path, effects_path, 1.0, 0.12)
    report_progress(65)
    if cancelled():
        return

    is_short = script.get("content_format") == "short"
    width, height = (720, 1280) if is_short else (1280, 720)
    video_path = directory / "pilot-short.mp4" if is_short else directory / "pilot-long.mp4"
    subtitle_path = directory / "pilot-short.srt" if is_short else directory / "pilot-long.srt"
    render = await asyncio.to_thread(
        _render_slideshow, image_files, mixed_path, video_path, subtitle_path,
        narration, width, height, direction["scenes"]
    )
    if cancelled():
        return
    manifest = {
        "project_id": project_id, "script_title": script.get("title"),
        "content_format": script.get("content_format"), "status": "rendered-needs-review",
        "source_sha256": source_hash, "scene_count": len(image_files),\n        "visual_direction_file": direction_path.name, "visual_direction": direction,
        "scene_files": [path.name for path in image_files],
        "voiceover_file": voice_path.name, "effects_file": effects_path.name,
        "mixed_audio_file": mixed_path.name, "sound_design": sound_design,
        "audio_mix": mix, "video_file": video_path.name, "subtitle_file": subtitle_path.name,
        "render": render, "human_review_required": True,
        "warnings": [
            "Sound textures change by scene but are procedural ambience, not bespoke recorded Foley or verified real-world sound effects.",
            "Visuals are AI-generated and require rights, accuracy and continuity review.",
            "Subtitles are sentence-timed estimates, not word-level speech recognition.",
            "Rendered output has not been uploaded or scheduled to YouTube."
        ]
    }
    (directory / "production-manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    report_progress(95)
    await asyncio.sleep(0)
