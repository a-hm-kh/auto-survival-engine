from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import subprocess
from pathlib import Path
from typing import Any

from app import database
from app.editorial import read_editorial_script
from app.editorial_voiceover import editorial_voiceover_status


class EditorialVideoError(RuntimeError):
    pass


def _project_root(project_id: str) -> Path:
    if not re.fullmatch(r"[0-9a-fA-F-]{36}", project_id):
        raise EditorialVideoError("Invalid project identifier.")
    return Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id


def _split_sentences(text: str, count: int) -> list[str]:
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]
    if not sentences:
        raise EditorialVideoError("Editorial narration is empty.")
    count = max(1, min(count, len(sentences)))
    groups: list[list[str]] = [[] for _ in range(count)]
    for index, sentence in enumerate(sentences):
        group = min(count - 1, index * count // len(sentences))
        groups[group].append(sentence)
    return [" ".join(group) for group in groups]


def _srt_timestamp(seconds: float) -> str:
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def _write_editorial_srt(path: Path, narration: str, duration: float, count: int) -> None:
    captions = _split_sentences(narration, count)
    weights = [max(1, len(item.split())) for item in captions]
    total = sum(weights)
    cursor = 0.0
    blocks = []
    for index, (caption, weight) in enumerate(zip(captions, weights), start=1):
        end = duration if index == len(captions) else cursor + duration * weight / total
        blocks.append(f"{index}\n{_srt_timestamp(cursor)} --> {_srt_timestamp(end)}\n{caption}")
        cursor = end
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8-sig")


def _probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise EditorialVideoError("FFprobe is missing. Install FFmpeg and add its bin folder to PATH.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True, timeout=30,
    )
    try:
        duration = float(result.stdout.strip())
    except ValueError as error:
        raise EditorialVideoError(f"Could not read voiceover duration: {path.name}.") from error
    if duration <= 0:
        raise EditorialVideoError("Editorial voiceover has an invalid duration.")
    return duration


def _source_signature(paths: list[Path], narration: str, script_type: str) -> str:
    digest = hashlib.sha256()
    digest.update(script_type.encode("utf-8"))
    digest.update(narration.encode("utf-8"))
    for path in paths:
        stat = path.stat()
        digest.update(f"{path.name}:{stat.st_size}:{stat.st_mtime_ns}".encode("utf-8"))
    return digest.hexdigest()


def _scene_narration_groups(narration: str, count: int) -> list[str]:
    sentences = [part.strip() for part in re.split(r"(?<=[.!?])\s+", narration.strip()) if part.strip()]
    if not sentences:
        raise EditorialVideoError("Narration is empty; cannot align scenes.")
    count = max(1, count)
    if len(sentences) < count:
        words = narration.strip().split()
        count = min(count, len(words))
        return [
            " ".join(words[index * len(words) // count:(index + 1) * len(words) // count])
            for index in range(count)
        ]
    groups: list[list[str]] = []
    for index in range(count):
        start = index * len(sentences) // count
        end = (index + 1) * len(sentences) // count
        groups.append(sentences[start:end])
    return [" ".join(group) for group in groups if group]


def _scene_durations(narration: str, count: int, duration: float) -> tuple[list[str], list[float]]:
    groups = _scene_narration_groups(narration, count)
    weights = [max(1, len(group.split())) for group in groups]
    total = sum(weights)
    durations = [duration * weight / total for weight in weights]
    if durations:
        durations[-1] = max(0.1, duration - sum(durations[:-1]))
    return groups, durations


def _write_scene_aligned_srt(path: Path, groups: list[str], durations: list[float]) -> None:
    if len(groups) != len(durations) or not groups:
        raise EditorialVideoError("Scene captions and scene durations do not match.")
    blocks = []
    cursor = 0.0
    for index, (caption, seconds) in enumerate(zip(groups, durations), start=1):
        end = cursor + seconds
        blocks.append(f"{index}\n{_srt_timestamp(cursor)} --> {_srt_timestamp(end)}\n{caption}")
        cursor = end
    path.write_text("\n\n".join(blocks) + "\n", encoding="utf-8-sig")


def _validate_rendered_output(path: Path, expected_width: int, expected_height: int,
                             expected_duration: float) -> dict[str, Any]:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise EditorialVideoError("FFprobe is missing; rendered output cannot be verified.")
    if not path.is_file() or path.stat().st_size == 0:
        raise EditorialVideoError("FFmpeg did not create a non-empty output video.")
    try:
        result = subprocess.run(
            [ffprobe, "-v", "error", "-show_streams", "-show_format", "-of", "json", str(path)],
            capture_output=True, text=True, check=True, timeout=45,
        )
        metadata = json.loads(result.stdout)
    except (subprocess.CalledProcessError, json.JSONDecodeError, OSError, TimeoutError) as error:
        raise EditorialVideoError(f"Could not inspect rendered video: {error}") from error
    streams = metadata.get("streams", []) if isinstance(metadata, dict) else []
    video_streams = [stream for stream in streams if stream.get("codec_type") == "video"]
    audio_streams = [stream for stream in streams if stream.get("codec_type") == "audio"]
    if not video_streams or not audio_streams:
        raise EditorialVideoError("Rendered video must contain both video and audio streams.")
    video = video_streams[0]
    width, height = video.get("width"), video.get("height")
    if width != expected_width or height != expected_height:
        raise EditorialVideoError(
            f"Rendered dimensions are {width}x{height}; expected {expected_width}x{expected_height}."
        )
    try:
        actual_duration = float(metadata.get("format", {}).get("duration"))
    except (TypeError, ValueError):
        raise EditorialVideoError("Rendered video has no valid duration metadata.")
    if actual_duration <= 0 or abs(actual_duration - expected_duration) > max(1.0, expected_duration * 0.03):
        raise EditorialVideoError(
            f"Rendered duration {actual_duration:.2f}s differs from voiceover duration {expected_duration:.2f}s."
        )
    return {
        "verified": True, "video_codec": video.get("codec_name"),
        "audio_codec": audio_streams[0].get("codec_name"),
        "width": width, "height": height,
        "duration_seconds": round(actual_duration, 2),
        "has_audio": True, "has_video": True,
    }


def _render_slideshow(images: list[Path], audio: Path, output: Path, subtitles: Path,
                      narration: str, width: int, height: int,
                      scene_directions: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise EditorialVideoError("FFmpeg is missing. Install FFmpeg and add its bin folder to PATH.")
    duration = _probe_duration(audio)
    if not images:
        raise EditorialVideoError("No generated scene images are available for this film.")
    scene_groups, scene_durations = _scene_durations(narration, len(images), duration)
    command = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error"]
    for image_path, seconds in zip(images, scene_durations):
        command += ["-loop", "1", "-framerate", "30", "-t", f"{seconds:.4f}", "-i", str(image_path)]
    audio_index = len(images)
    command += ["-i", str(audio)]
    filters = []
    labels = []
    camera_moves: list[str] = []
    for index, seconds in enumerate(scene_durations):
        label = f"v{index}"
        frames = max(1, round(seconds * 30))
        requested = ""
        if scene_directions and index < len(scene_directions):
            requested = str(scene_directions[index].get("camera_movement") or "")
        if requested == "slow push-in":
            zoom = "min(zoom+0.00055,1.06)"
            motion = "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            motion_name = "slow-push-in"
        elif requested == "slow pull-back":
            zoom = "max(1.0,1.06-on*0.00055)"
            motion = "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)'"
            motion_name = "slow-pull-back"
        elif requested == "gentle lateral drift":
            zoom = "1.04"
            motion = f"x='(iw-iw/zoom)*min(on/{frames},1)':y='ih/2-(ih/zoom/2)'"
            motion_name = "gentle-lateral-drift"
        elif index % 2 == 0:
            zoom = "min(zoom+0.00055,1.06)"
            motion = f"x='(iw-iw/zoom)*min(on/{frames},1)':y='ih/2-(ih/zoom/2)'"
            motion_name = "slow-left-to-right-push"
        else:
            zoom = "min(zoom+0.00055,1.06)"
            motion = f"x='(iw-iw/zoom)*(1-min(on/{frames},1))':y='ih/2-(ih/zoom/2)'"
            motion_name = "slow-right-to-left-pull"
        camera_moves.append(motion_name)
        filters.append(
            f"[{index}:v]scale={width}:{height}:force_original_aspect_ratio=increase,"
            f"crop={width}:{height},setsar=1,zoompan=z='{zoom}':"
            f"{motion}:d=1:s={width}x{height}:fps=30,format=yuv420p[{label}]"
        )
        labels.append(f"[{label}]")
    filters.append("".join(labels) + f"concat=n={len(images)}:v=1:a=0[vout]")
    command += [
        "-filter_complex", ";".join(filters), "-map", "[vout]", "-map", f"{audio_index}:a:0",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-t", f"{duration:.3f}", "-movflags", "+faststart",
        str(output),
    ]
    try:
        subprocess.run(command, capture_output=True, text=True, check=True,
                       timeout=max(240, int(duration * 15)))
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or "Unknown FFmpeg error")[-1800:]
        raise EditorialVideoError(f"Editorial video rendering failed: {detail}") from error
    technical_check = _validate_rendered_output(output, width, height, duration)
    _write_scene_aligned_srt(subtitles, scene_groups, scene_durations)
    return {
        "video_file": output.name, "subtitle_file": subtitles.name,
        "duration_seconds": round(duration, 2), "resolution": f"{width}x{height}",
        "fps": 30, "image_count": len(images), "audio_file": audio.name,
        "technical_check": technical_check,
        "scene_timing": [
            {"scene_index": index + 1, "duration_seconds": round(seconds, 3),
             "caption": group, "camera_motion": (
                 camera_moves[index]
             )}
            for index, (group, seconds) in enumerate(zip(scene_groups, scene_durations))
        ],
        "timing_method": "narration sentence groups weighted by word count; approximate, not speech-recognition alignment",
    }


def _representative_images(project_id: str, first_day: int, last_day: int) -> list[Path]:
    images: list[Path] = []
    plans_by_batch: dict[int, dict[int, dict[str, Any]]] = {}
    for day_number in range(first_day, last_day + 1):
        batch = ((day_number - 1) // 10) + 1
        if batch not in plans_by_batch:
            plans_by_batch[batch] = {
                item["day_number"]: item for item in database.fetch_scene_plans(project_id, batch)
            }
        plan = plans_by_batch[batch].get(day_number)
        if not plan:
            raise EditorialVideoError(f"Build shot lists for day {day_number} before assembling the film.")
        scenes = [scene for scene in plan.get("scenes", [])
                  if scene.get("asset_status") == "generated" and scene.get("image_file")]
        if not scenes:
            raise EditorialVideoError(f"Generate at least one scene image for day {day_number}.")
        scene = max(scenes, key=lambda item: len(str(item.get("narration_segment", "")).split()))
        image_name = scene["image_file"]
        if Path(image_name).name != image_name or not re.fullmatch(r"day-\d{3}-shot-\d{2}\.(png|jpg)", image_name):
            raise EditorialVideoError(f"Day {day_number} has an invalid image filename.")
        image_path = _project_root(project_id) / f"batch-{batch:02d}" / "images" / image_name
        if not image_path.is_file() or image_path.stat().st_size == 0:
            raise EditorialVideoError(f"Day {day_number} image is missing: {image_name}.")
        images.append(image_path)
    return images


async def render_editorial_video(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    script_type = payload.get("script_type")
    if not isinstance(project_id, str) or script_type not in {"short", "long"}:
        raise EditorialVideoError("Job payload must contain project_id and script_type (short or long).")
    script = read_editorial_script(project_id, payload.get("batch_number") if script_type == "short" else None)
    if not script or not isinstance(script.get("narration"), str) or not script["narration"].strip():
        raise EditorialVideoError("Generate and review the editorial script before rendering.")
    batch = payload.get("batch_number") if script_type == "short" else None
    if script_type == "short" and (not isinstance(batch, int) or not 1 <= batch <= 10):
        raise EditorialVideoError("Short render requires batch_number (1-10).")
    days = database.fetch_story_days(project_id, batch) if batch else database.fetch_story_days(project_id)
    expected = list(range((batch - 1) * 10 + 1, batch * 10 + 1)) if batch else list(range(1, 101))
    by_day = {item["day_number"]: item for item in days}
    if set(by_day) != set(expected) or any(by_day[number]["status"] != "approved" for number in expected):
        raise EditorialVideoError("All source story days must exist and remain approved.")
    voice_status = editorial_voiceover_status(project_id, script_type, batch)
    if not voice_status:
        raise EditorialVideoError("Generate the current editorial voiceover before rendering.")
    output_dir = (_project_root(project_id) / "editorial" /
                  (f"batch-{batch:02d}" if batch else ""))
    output_dir.mkdir(parents=True, exist_ok=True)
    audio_path = output_dir / voice_status["audio_file"]
    if not audio_path.is_file():
        raise EditorialVideoError("Editorial voiceover MP3 is missing.")
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        raise EditorialVideoError("Install FFmpeg (including FFprobe) and add its bin folder to PATH.")
    images = _representative_images(project_id, expected[0], expected[-1])
    width, height = (1080, 1920) if script_type == "short" else (1920, 1080)
    output_name = "batch-short.mp4" if script_type == "short" else "full-film.mp4"
    subtitle_name = "batch-short.srt" if script_type == "short" else "full-film.srt"
    output_path, subtitle_path = output_dir / output_name, output_dir / subtitle_name
    manifest_path = output_dir / "video-manifest.json"
    previous = {}
    if manifest_path.is_file():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = {}
    signature = _source_signature(images + [audio_path], script["narration"], script_type)
    if (output_path.is_file() and output_path.stat().st_size > 0
            and subtitle_path.is_file() and previous.get("source_signature") == signature):
        report_progress(95)
        return
    if cancelled():
        return
    report_progress(10)
    item = await asyncio.to_thread(
        _render_slideshow, images, audio_path, output_path, subtitle_path,
        script["narration"], width, height,
    )
    if cancelled():
        return
    item.update({
        "project_id": project_id, "script_type": script_type, "batch_number": batch,
        "format": "vertical_batch_short" if script_type == "short" else "horizontal_long_form",
        "source_days": expected, "source_signature": signature,
    })
    manifest_path.write_text(json.dumps(item, ensure_ascii=False, indent=2), encoding="utf-8")
    report_progress(95)
    await asyncio.sleep(0)
