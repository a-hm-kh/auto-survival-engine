from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
from pathlib import Path
from typing import Any

from app import database


class VideoRenderError(RuntimeError):
    pass


def _base_dir(project_id: str, batch_number: int) -> Path:
    return (Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" /
            "projects" / project_id / f"batch-{batch_number:02d}")


def _probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise VideoRenderError("FFprobe is missing. Install FFmpeg and add its bin folder to PATH.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True, timeout=30,
    )
    try:
        duration = float(result.stdout.strip())
    except ValueError as error:
        raise VideoRenderError(f"Could not read media duration: {path.name}.") from error
    if duration <= 0:
        raise VideoRenderError(f"Media has invalid duration: {path.name}.")
    return duration


def _srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _write_srt(path: Path, scenes: list[dict[str, Any]], total_duration: float) -> None:
    weights = [max(1, len(str(scene.get("narration_segment", "")).split())) for scene in scenes]
    total_words = sum(weights)
    cursor = 0.0
    blocks = []
    for index, (scene, weight) in enumerate(zip(scenes, weights), start=1):
        end = total_duration if index == len(scenes) else cursor + total_duration * weight / total_words
        caption = str(scene.get("narration_segment", "")).strip()
        if caption:
            blocks.append(f"{index}\n{_srt_timestamp(cursor)} --> {_srt_timestamp(end)}\n{caption}")
        cursor = end
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8-sig")


def _source_signature(paths: list[Path]) -> list[dict[str, Any]]:
    return [{"name": path.name, "size": path.stat().st_size, "mtime_ns": path.stat().st_mtime_ns}
            for path in paths]


def _render_day(day_number: int, scenes: list[dict[str, Any]], images_dir: Path,
                audio_path: Path, output_path: Path, srt_path: Path) -> dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise VideoRenderError("FFmpeg is missing. Install FFmpeg and add its bin folder to PATH.")
    duration = _probe_duration(audio_path)
    weights = [max(1, len(str(scene.get("narration_segment", "")).split())) for scene in scenes]
    total_words = sum(weights)
    scene_durations = [duration * weight / total_words for weight in weights]
    command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    source_paths: list[Path] = []
    for scene, clip_duration in zip(scenes, scene_durations):
        image_name = scene.get("image_file")
        if not image_name or Path(image_name).name != image_name:
            raise VideoRenderError(f"Day {day_number}: a shot has no valid generated image.")
        image_path = images_dir / image_name
        if not image_path.is_file() or image_path.stat().st_size == 0:
            raise VideoRenderError(f"Day {day_number}: image asset is missing: {image_name}.")
        source_paths.append(image_path)
        command += ["-loop", "1", "-framerate", "30", "-t", f"{clip_duration:.4f}",
                    "-i", str(image_path)]
    audio_index = len(scenes)
    command += ["-i", str(audio_path)]
    filters = []
    labels = []
    for index in range(len(scenes)):
        label = f"v{index}"
        filters.append(
            f"[{index}:v]scale=1080:1920:force_original_aspect_ratio=increase,"
            f"crop=1080:1920,setsar=1,zoompan=z='min(zoom+0.0005,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d=1:s=1080x1920:fps=30,format=yuv420p[{label}]"
        )
        labels.append(f"[{label}]")
    filters.append("".join(labels) + f"concat=n={len(scenes)}:v=1:a=0[vout]")
    command += [
        "-filter_complex", ";".join(filters), "-map", "[vout]",
        "-map", f"{audio_index}:a:0", "-c:v", "libx264", "-preset", "veryfast",
        "-crf", "23", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
        "-t", f"{duration:.3f}", "-movflags", "+faststart", str(output_path),
    ]
    try:
        subprocess.run(command, capture_output=True, text=True, check=True,
                       timeout=max(180, int(duration * 12)))
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or "Unknown FFmpeg error")[-1800:]
        raise VideoRenderError(f"Video rendering failed for day {day_number}: {detail}") from error
    _write_srt(srt_path, scenes, duration)
    return {"day_number": day_number, "video_file": output_path.name,
            "subtitle_file": srt_path.name, "duration_seconds": round(duration, 2),
            "resolution": "1080x1920", "fps": 30,
            "images": [path.name for path in source_paths], "audio_file": audio_path.name}


async def render_video_batch(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    batch_number = payload.get("batch_number")
    if not project_id or not isinstance(batch_number, int) or not 1 <= batch_number <= 10:
        raise VideoRenderError("Job payload must contain project_id and batch_number (1-10).")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise VideoRenderError("Install FFmpeg (including FFprobe) and add its bin folder to PATH.")
    plans = database.fetch_scene_plans(project_id, batch_number)
    expected_days = set(range((batch_number - 1) * 10 + 1, batch_number * 10 + 1))
    by_day = {plan["day_number"]: plan for plan in plans}
    if set(by_day) != expected_days:
        raise VideoRenderError("Build shot lists for all ten days before rendering.")
    days = {day["day_number"]: day for day in database.fetch_story_days(project_id, batch_number)}
    if any(number not in days or days[number]["status"] != "approved" for number in expected_days):
        raise VideoRenderError("All ten story days must remain approved before rendering.")
    base = _base_dir(project_id, batch_number)
    images_dir = base / "images"
    voice_dir = base / "voice"
    voice_manifest_path = voice_dir / "manifest.json"
    if not voice_manifest_path.is_file():
        raise VideoRenderError("Generate the voiceover batch before rendering video.")
    voice_manifest = json.loads(voice_manifest_path.read_text(encoding="utf-8"))
    voice_files = {item["day_number"]: item["audio_file"] for item in voice_manifest.get("items", [])}
    sound_manifest_path = voice_dir / "soundscape-manifest.json"
    sound_items = {}
    if sound_manifest_path.is_file():
        sound_items = {item["day_number"]: item for item in
                       json.loads(sound_manifest_path.read_text(encoding="utf-8")).get("items", [])}
    output_dir = base / "video"
    output_dir.mkdir(parents=True, exist_ok=True)
    previous_path = output_dir / "manifest.json"
    previous = {}
    if previous_path.is_file():
        previous = {item["day_number"]: item for item in
                    json.loads(previous_path.read_text(encoding="utf-8")).get("items", [])}
    completed = []
    for index, day_number in enumerate(sorted(expected_days), start=1):
        if cancelled():
            return
        if day_number not in voice_files:
            raise VideoRenderError(f"Voiceover manifest has no audio for day {day_number}.")
        voice_name = voice_files[day_number]
        audio_name = sound_items.get(day_number, {}).get("mixed_file") or voice_name
        audio_path = voice_dir / audio_name
        if Path(audio_name).name != audio_name or not audio_path.is_file():
            raise VideoRenderError(f"Audio file is missing for day {day_number}: {audio_name}.")
        plan = by_day[day_number]
        scenes = plan.get("scenes", [])
        if not scenes or any(scene.get("asset_status") != "generated" for scene in scenes):
            raise VideoRenderError(f"Day {day_number}: generate every shot image before rendering.")
        image_paths = [images_dir / str(scene.get("image_file", "")) for scene in scenes]
        if any(not path.is_file() for path in image_paths):
            raise VideoRenderError(f"Day {day_number}: one or more generated images are missing.")
        output_path = output_dir / f"day-{day_number:03d}-vertical.mp4"
        srt_path = output_dir / f"day-{day_number:03d}.srt"
        sources = image_paths + [audio_path]
        signature = _source_signature(sources)
        old = previous.get(day_number, {})
        if (output_path.is_file() and output_path.stat().st_size > 0
                and old.get("source_signature") == signature
                and srt_path.is_file()):
            item = old
        else:
            item = await asyncio.to_thread(
                _render_day, day_number, scenes, images_dir, audio_path, output_path, srt_path
            )
            item["source_signature"] = signature
        completed.append(item)
        (output_dir / "manifest.json").write_text(json.dumps({
            "project_id": project_id, "batch_number": batch_number,
            "format": "daily_vertical_clips_not_a_batch_short",
            "items": completed + [entry for entry in previous.values()
                                  if entry["day_number"] not in {x["day_number"] for x in completed}],
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        report_progress(int(index / 10 * 95))
    report_progress(95)
