from __future__ import annotations

import asyncio
import json
from pathlib import Path
from typing import Any

import edge_tts

from app import database


VOICE = "en-US-GuyNeural"
RATE = "+0%"
PITCH = "+0Hz"


class VoiceoverError(RuntimeError):
    pass


def _output_dir(project_id: str, batch_number: int) -> Path:
    root = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects"
    return root / project_id / f"batch-{batch_number:02d}" / "voice"


async def generate_voiceover_batch(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    batch_number = payload.get("batch_number")
    if not project_id or not isinstance(batch_number, int) or not 1 <= batch_number <= 10:
        raise VoiceoverError("Job payload must contain project_id and batch_number (1-10).")

    days = database.fetch_story_days(project_id, batch_number)
    start_day = (batch_number - 1) * 10 + 1
    expected = list(range(start_day, start_day + 10))
    by_number = {day["day_number"]: day for day in days}
    missing_days = [number for number in expected if number not in by_number]
    if missing_days:
        raise VoiceoverError(f"Story batch is incomplete. Missing days: {missing_days}.")
    unapproved = [number for number in expected if by_number[number]["status"] != "approved"]
    if unapproved:
        raise VoiceoverError(
            f"Approve all ten story days before voiceover generation. Not approved: {unapproved}."
        )

    output_dir = _output_dir(project_id, batch_number)
    output_dir.mkdir(parents=True, exist_ok=True)
    manifest_path = output_dir / "manifest.json"
    completed: list[dict[str, Any]] = []
    for index, day_number in enumerate(expected):
        if cancelled():
            return
        day = by_number[day_number]
        target = output_dir / f"day-{day_number:03d}.mp3"
        if not target.is_file() or target.stat().st_size == 0:
            narration = day["narration"].strip()
            if not narration:
                raise VoiceoverError(f"Day {day_number} has empty narration.")
            try:
                communicate = edge_tts.Communicate(
                    narration, VOICE, rate=RATE, pitch=PITCH
                )
                await communicate.save(str(target))
            except Exception as error:
                raise VoiceoverError(
                    f"Voice generation failed for day {day_number}: {type(error).__name__}: {error}"
                ) from error
        completed.append({
            "day_number": day_number,
            "title": day["title"],
            "audio_file": target.name,
            "voice": VOICE,
            "status": "generated",
        })
        manifest_path.write_text(
            json.dumps(
                {
                    "project_id": project_id,
                    "batch_number": batch_number,
                    "voice": VOICE,
                    "items": completed,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
        report_progress(int(((index + 1) / len(expected)) * 95))
        await asyncio.sleep(0)
