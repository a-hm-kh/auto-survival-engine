from __future__ import annotations

import asyncio
import json
import math
import random
import shutil
import struct
import subprocess
import wave
from pathlib import Path
from typing import Any

from app import database

VOICE_GAIN = 1.0
SFX_GAIN = 0.18  # Effects begin about 15 dB below narration.
SAMPLE_RATE = 22050


class SoundEffectsError(RuntimeError):
    pass


def _output_dir(project_id: str, batch_number: int) -> Path:
    return Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / f"batch-{batch_number:02d}" / "voice"


def _effect_profile(narration: str) -> str:
    text = narration.lower()
    for keywords, profile in [
        (("rain", "storm", "downpour", "thunder"), "rain"),
        (("fire", "flame", "burn", "campfire"), "fire"),
        (("water", "river", "creek", "splash", "ocean"), "water"),
        (("footstep", "walk", "running", "boots"), "steps"),
        (("wind", "gust", "howl", "blizzard", "snow"), "wind"),
        (("impact", "crash", "slam", "break", "hit"), "impact"),
        (("heartbeat", "pulse", "fear", "panic"), "heartbeat"),
    ]:
        if any(word in text for word in keywords):
            return profile
    return "wind"


def _write_effect_track(path: Path, duration: float, profile: str, seed: int) -> None:
    """Create a lightweight procedural ambience/effect bed; no model download or GPU required."""
    frames = max(SAMPLE_RATE, int(duration * SAMPLE_RATE))
    rng = random.Random(seed)
    phase = 0.0
    previous = 0.0
    samples = bytearray()
    for index in range(frames):
        t = index / SAMPLE_RATE
        noise = rng.uniform(-1.0, 1.0)
        if profile in {"rain", "water", "wind"}:
            cutoff = {"rain": 0.18, "water": 0.08, "wind": 0.035}[profile]
            previous += cutoff * (noise - previous)
            value = previous * (0.17 if profile == "wind" else 0.13)
            if profile == "rain":
                value += noise * (0.025 if rng.random() > 0.985 else 0.008)
        elif profile == "fire":
            previous += 0.12 * (noise - previous)
            crackle = noise * (0.10 if rng.random() > 0.997 else 0.012)
            value = previous * 0.08 + crackle
        elif profile == "steps":
            beat = max(0.0, math.sin(2 * math.pi * 1.7 * t)) ** 24
            value = noise * 0.012 + beat * math.sin(2 * math.pi * 72 * t) * 0.12
        elif profile == "heartbeat":
            beat = max(0.0, math.sin(2 * math.pi * 1.25 * t)) ** 18
            value = noise * 0.006 + beat * math.sin(2 * math.pi * 48 * t) * 0.16
        else:  # impacts: sparse, soft low-frequency thuds under the voice
            beat = max(0.0, math.sin(2 * math.pi * 0.22 * t)) ** 36
            value = noise * 0.008 + beat * math.sin(2 * math.pi * 55 * t) * 0.14
        # Fade the bed at both ends to avoid clicks.
        fade = min(1.0, index / (SAMPLE_RATE * 0.6), (frames - index - 1) / (SAMPLE_RATE * 0.8))
        value = max(-0.8, min(0.8, value * max(0.0, fade)))
        samples.extend(struct.pack("<h", int(value * 32767)))
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(SAMPLE_RATE)
        wav.writeframes(samples)


def _write_scene_effect_track(path: Path, narration: str, scene_descriptions: list[str],
                              duration: float, seed: int) -> dict[str, Any]:
    """Build a deterministic ambience bed whose texture changes with each narrated scene."""
    from app.editorial_video import _scene_durations

    if not scene_descriptions or not 1.0 <= duration <= 7200:
        raise SoundEffectsError("Scene sound design needs scenes and a valid audio duration.")
    groups, durations = _scene_durations(narration, len(scene_descriptions), duration)
    if len(groups) != len(scene_descriptions):
        raise SoundEffectsError("Scene descriptions and narration groups do not align.")
    temporary_paths: list[Path] = []
    scene_profiles: list[str] = []
    try:
        raw_segments: list[bytes] = []
        target_frames = round(duration * SAMPLE_RATE)
        frames_written = 0
        for index, (description, caption, seconds) in enumerate(
            zip(scene_descriptions, groups, durations), start=1
        ):
            profile = _effect_profile(f"{description} {caption}")
            scene_profiles.append(profile)
            segment_path = path.with_name(f"{path.stem}-scene-{index:02d}.wav")
            temporary_paths.append(segment_path)
            required_frames = (
                target_frames - frames_written if index == len(scene_descriptions)
                else round(seconds * SAMPLE_RATE)
            )
            _write_effect_track(
                segment_path, (required_frames + 1) / SAMPLE_RATE, profile, seed + index * 7919
            )
            with wave.open(str(segment_path), "rb") as source:
                if source.getnchannels() != 1 or source.getsampwidth() != 2 or source.getframerate() != SAMPLE_RATE:
                    raise SoundEffectsError("Scene effect segment has an unexpected audio format.")
                segment = source.readframes(required_frames)
                raw_segments.append(segment)
                frames_written += len(segment) // (source.getnchannels() * source.getsampwidth())
        with wave.open(str(path), "wb") as target:
            target.setnchannels(1)
            target.setsampwidth(2)
            target.setframerate(SAMPLE_RATE)
            for raw in raw_segments:
                target.writeframesraw(raw)
        return {
            "mode": "scene-specific-procedural-ambience",
            "scene_profiles": scene_profiles,
            "scene_count": len(scene_profiles),
            "duration_seconds": round(duration, 2),
            "limitations": "Procedural textures are illustrative ambience, not recorded Foley or verified real-world sound.",
        }
    finally:
        for temporary_path in temporary_paths:
            temporary_path.unlink(missing_ok=True)


def _probe_duration(path: Path) -> float:
    ffprobe = shutil.which("ffprobe")
    if not ffprobe:
        raise SoundEffectsError("FFprobe is missing. Install FFmpeg and add its bin folder to PATH.")
    result = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        capture_output=True, text=True, check=True, timeout=30,
    )
    try:
        duration = float(result.stdout.strip())
    except ValueError as error:
        raise SoundEffectsError(f"Could not read voiceover duration for {path.name}.") from error
    if duration <= 0:
        raise SoundEffectsError(f"Voiceover has invalid duration: {path.name}.")
    return duration


def _mix_day(voice_path: Path, output_path: Path, effects_path: Path, voice_gain: float = 1.0, effects_gain: float = 0.18) -> dict[str, Any]:
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        raise SoundEffectsError("FFmpeg is missing. Install FFmpeg and add its bin folder to PATH.")
    duration = _probe_duration(voice_path)
    command = [
        ffmpeg, "-y", "-i", str(voice_path), "-i", str(effects_path),
        "-filter_complex",
        f"[0:a]volume={voice_gain}[voice];"
        f"[1:a]volume={effects_gain}[sfxlow];"
        "[sfxlow][voice]sidechaincompress=threshold=0.025:ratio=8:attack=15:release=300[sfxduck];"
        "[voice][sfxduck]amix=inputs=2:duration=first:dropout_transition=2,"
        "alimiter=limit=0.95[out]",
        "-map", "[out]", "-c:a", "libmp3lame", "-b:a", "160k",
        "-t", f"{duration:.3f}", str(output_path),
    ]
    try:
        subprocess.run(command, capture_output=True, text=True, check=True, timeout=max(120, int(duration * 4)))
    except subprocess.CalledProcessError as error:
        detail = (error.stderr or error.stdout or "Unknown FFmpeg error")[-1200:]
        raise SoundEffectsError(f"Audio mixing failed: {detail}") from error
    return {"duration_seconds": round(duration, 2), "voice_gain": voice_gain,
            "effects_gain": effects_gain, "ducking": True, "limiter": 0.95}


async def generate_sound_effects_batch(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    batch_number = payload.get("batch_number")
    voice_gain = float(payload.get("voice_gain", VOICE_GAIN))
    effects_gain = float(payload.get("effects_gain", SFX_GAIN))
    if not 0.5 <= voice_gain <= 1.25 or not 0.02 <= effects_gain <= 0.35:
        raise SoundEffectsError("Audio levels are outside the supported range.")
    if effects_gain > voice_gain * 0.35:
        raise SoundEffectsError("Effects must remain at least 9 dB below the narration level.");
    if not project_id or not isinstance(batch_number, int) or not 1 <= batch_number <= 10:
        raise SoundEffectsError("Job payload must contain project_id and batch_number (1-10).")

    output_dir = _output_dir(project_id, batch_number)
    manifest_path = output_dir / "soundscape-manifest.json"
    voice_manifest_path = output_dir / "manifest.json"
    if not voice_manifest_path.is_file():
        raise SoundEffectsError("Generate the voiceover batch before adding sound effects.")
    voice_manifest = json.loads(voice_manifest_path.read_text(encoding="utf-8"))
    voice_files = {item["day_number"]: item["audio_file"] for item in voice_manifest.get("items", [])}
    start = (batch_number - 1) * 10 + 1
    days = {day["day_number"]: day for day in database.fetch_story_days(project_id, batch_number)}
    if any(number not in days or days[number]["status"] != "approved" for number in range(start, start + 10)):
        raise SoundEffectsError("All ten story days must remain approved before sound design.")

    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        raise SoundEffectsError("Install FFmpeg (including FFprobe) and add its bin folder to PATH.")
    output_dir.mkdir(parents=True, exist_ok=True)
    previous = {}
    if manifest_path.is_file():
        previous = {item["day_number"]: item for item in json.loads(manifest_path.read_text(encoding="utf-8")).get("items", [])}
    completed = []
    for index, day_number in enumerate(range(start, start + 10)):
        if cancelled():
            return
        if day_number not in voice_files:
            raise SoundEffectsError(f"Voiceover file for day {day_number} is missing from its manifest.")
        voice_path = output_dir / voice_files[day_number]
        if not voice_path.is_file():
            raise SoundEffectsError(f"Voiceover file is missing: {voice_path.name}.")
        profile = _effect_profile(days[day_number]["narration"])
        effects_path = output_dir / f"day-{day_number:03d}-effects.wav"
        mixed_path = output_dir / f"day-{day_number:03d}-mixed.mp3"
        if not effects_path.is_file():
            duration = _probe_duration(voice_path)
            _write_effect_track(effects_path, duration, profile, day_number * 7919 + batch_number)
        prior_settings = previous.get(day_number, {})
        levels_match = (prior_settings.get("voice_gain") == voice_gain and
                        prior_settings.get("effects_gain") == effects_gain)
        if not mixed_path.is_file() or not levels_match:
            settings = await asyncio.to_thread(_mix_day, voice_path, mixed_path, effects_path, voice_gain, effects_gain)
        else:
            settings = prior_settings
        completed.append({"day_number": day_number, "profile": profile,
                          "voice_file": voice_path.name, "effects_file": effects_path.name,
                          "mixed_file": mixed_path.name, **settings})
        manifest_path.write_text(json.dumps({
            "project_id": project_id, "batch_number": batch_number,
            "mix_policy": "Voice is primary; effects are kept at least 9 dB below voice and ducked under speech; peak limiter at -0.45 dBFS.",
            "items": completed,
        }, ensure_ascii=False, indent=2), encoding="utf-8")
        report_progress(int((index + 1) / 10 * 95))
        await asyncio.sleep(0)
