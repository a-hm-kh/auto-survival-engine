from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path
from typing import Any

import edge_tts

from app.editorial import read_editorial_script
from app.voiceover import VOICE, RATE, PITCH


class EditorialVoiceoverError(RuntimeError):
    pass


def _editorial_dir(project_id: str, script_type: str, batch_number: int | None) -> Path:
    root = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project_id / "editorial"
    if script_type == "short":
        if batch_number is None or not 1 <= batch_number <= 10:
            raise EditorialVoiceoverError("Short voiceover requires batch_number (1-10).")
        return root / f"batch-{batch_number:02d}"
    if script_type == "long":
        return root
    raise EditorialVoiceoverError("script_type must be short or long.")


async def generate_editorial_voiceover(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    script_type = payload.get("script_type")
    batch_number = payload.get("batch_number") if script_type == "short" else None
    if not isinstance(project_id, str) or not project_id:
        raise EditorialVoiceoverError("Job payload must contain project_id.")
    script = read_editorial_script(project_id, batch_number)
    if not script or not isinstance(script.get("narration"), str) or not script["narration"].strip():
        raise EditorialVoiceoverError("Generate and save the editorial script before its voiceover.")
    narration = script["narration"].strip()
    source_hash = hashlib.sha256(narration.encode("utf-8")).hexdigest()
    output_dir = _editorial_dir(project_id, script_type, batch_number)
    output_dir.mkdir(parents=True, exist_ok=True)
    audio_name = "short-voice.mp3" if script_type == "short" else "long-voice.mp3"
    manifest_path = output_dir / "voiceover-manifest.json"
    audio_path = output_dir / audio_name
    if audio_path.is_file() and audio_path.stat().st_size > 0 and manifest_path.is_file():
        try:
            previous = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError):
            previous = {}
        if previous.get("source_sha256") == source_hash:
            report_progress(95)
            return
    if cancelled():
        return
    try:
        communicate = edge_tts.Communicate(narration, VOICE, rate=RATE, pitch=PITCH)
        await communicate.save(str(audio_path))
    except Exception as error:
        raise EditorialVoiceoverError(
            f"Editorial voiceover failed: {type(error).__name__}: {error}"
        ) from error
    if cancelled():
        return
    if not audio_path.is_file() or audio_path.stat().st_size == 0:
        raise EditorialVoiceoverError("The voice provider returned no audio file.")
    manifest = {
        "project_id": project_id,
        "script_type": script_type,
        "batch_number": batch_number,
        "audio_file": audio_name,
        "voice": VOICE,
        "source_sha256": source_hash,
        "word_count": script.get("word_count"),
        "status": "generated",
    }
    manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    report_progress(95)
    await asyncio.sleep(0)


def editorial_voiceover_status(project_id: str, script_type: str, batch_number: int | None = None) -> dict[str, Any] | None:
    directory = _editorial_dir(project_id, script_type, batch_number)
    manifest_path = directory / "voiceover-manifest.json"
    if not manifest_path.is_file():
        return None
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise EditorialVoiceoverError(f"Could not read voiceover manifest: {error}") from error
    audio_path = directory / manifest.get("audio_file", "")
    if not audio_path.is_file():
        return None
    script = read_editorial_script(project_id, batch_number if script_type == "short" else None)
    if not script or hashlib.sha256(script.get("narration", "").strip().encode("utf-8")).hexdigest() != manifest.get("source_sha256"):
        return None
    return manifest
