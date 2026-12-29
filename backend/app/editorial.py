from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any

from app import database
from app.providers import chat_json


class EditorialError(RuntimeError):
    pass


def _output_dir(project_id: str) -> Path:
    return (Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" /
            "projects" / project_id / "editorial")


def _load_payload(job: dict[str, Any]) -> dict[str, Any]:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        payload = json.loads(payload)
    return payload


def _word_count(text: str) -> int:
    return len(re.findall(r"\b[\w'-]+\b", text))


def _validate_script(result: dict[str, Any], minimum: int, maximum: int,
                     label: str) -> dict[str, Any]:
    title = result.get("title")
    narration = result.get("narration")
    beats = result.get("visual_beats")
    if not isinstance(title, str) or not title.strip():
        raise EditorialError(f"{label} response has no title.")
    if not isinstance(narration, str) or not narration.strip():
        raise EditorialError(f"{label} response has no narration.")
    count = _word_count(narration)
    if not minimum <= count <= maximum:
        raise EditorialError(
            f"{label} narration has {count} words; expected {minimum}-{maximum}. Retry generation."
        )
    if not isinstance(beats, list) or len(beats) < 5 or not all(
        isinstance(item, str) and item.strip() for item in beats
    ):
        raise EditorialError(f"{label} must include at least five concise visual beats.")
    return {
        "title": title.strip(),
        "narration": narration.strip(),
        "word_count": count,
        "estimated_duration_seconds": round(count / 135 * 60),
        "visual_beats": [item.strip() for item in beats[:12]],
    }


async def generate_batch_short_script(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = _load_payload(job)
    project_id = payload.get("project_id")
    batch = payload.get("batch_number")
    if not project_id or not isinstance(batch, int) or not 1 <= batch <= 10:
        raise EditorialError("Job payload must contain project_id and batch_number (1-10).")
    days = database.fetch_story_days(project_id, batch)
    start = (batch - 1) * 10 + 1
    expected = list(range(start, start + 10))
    by_number = {item["day_number"]: item for item in days}
    if set(by_number) != set(expected):
        raise EditorialError("All ten days in this batch must exist before writing its Short.")
    if any(by_number[number]["status"] != "approved" for number in expected):
        raise EditorialError("Approve all ten days before writing the batch Short.")
    if cancelled():
        return
    bible = database.fetch_story_bible(project_id) or {}
    source = [{
        "day": number,
        "title": by_number[number]["title"],
        "narration": by_number[number]["narration"],
    } for number in expected]
    result = await chat_json([
        {"role": "system", "content":
         "You are an expert YouTube Shorts story editor. Write a gripping, coherent, "
         "voiceover-ready English recap in second person ('you'). Use only events and facts "
         "in the supplied story; do not invent events, resources, injuries, locations, or outcomes. "
         "Preserve the chronology and the unresolved mystery. No headings inside narration. Return JSON only."},
        {"role": "user", "content": json.dumps({
            "story_bible": {key: bible.get(key, "") for key in
                            ("setting", "protagonist", "survival_rules", "tone_and_style", "continuity_notes")},
            "batch": batch,
            "days": source,
            "requirements": {
                "narration": "105-125 words, designed for a 45-60 second YouTube Short at natural pace.",
                "visual_beats": "Provide 6-8 short visual beats using moments already present in these days.",
                "structure": "Immediate hook, escalating survival problem, meaningful turning point, final unresolved hook.",
                "output": {"title": "Short title", "narration": "Complete spoken recap",
                           "visual_beats": ["visual beat 1", "visual beat 2"]}
            }
        }, ensure_ascii=False)}
    ])
    if cancelled():
        return
    script = _validate_script(result, 105, 125, f"Batch {batch} Short")
    script.update({"project_id": project_id, "batch_number": batch,
                   "format": "youtube_short", "source_days": expected})
    target_dir = _output_dir(project_id) / f"batch-{batch:02d}"
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "short-script.json"
    target.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    report_progress(95)


async def generate_long_script(job: dict[str, Any], report_progress, cancelled) -> None:
    payload = _load_payload(job)
    project_id = payload.get("project_id")
    if not project_id:
        raise EditorialError("Job payload must contain project_id.")
    days = database.fetch_story_days(project_id)
    by_number = {item["day_number"]: item for item in days}
    expected = list(range(1, 101))
    if set(by_number) != set(expected):
        missing = [number for number in expected if number not in by_number]
        raise EditorialError(f"The complete 100-day story is required. Missing days: {missing[:20]}.")
    if any(by_number[number]["status"] != "approved" for number in expected):
        raise EditorialError("Approve all 100 days before writing the long-form film.")
    if cancelled():
        return
    bible = database.fetch_story_bible(project_id) or {}
    outline = []
    for number in expected:
        day = by_number[number]
        narration = day["narration"].strip()
        outline.append({
            "day": number,
            "title": day["title"],
            "opening": narration[:360],
            "ending": narration[-260:],
        })
    result = await chat_json([
        {"role": "system", "content":
         "You are a senior documentary screenwriter adapting a 100-day survival story into one "
         "coherent 8-10 minute YouTube film. Write in English, second person ('you'), cinematic but "
         "grounded. Use only supplied canon; never invent plot events, equipment, supplies, injuries, "
         "weather, locations, or resolutions. Preserve the true chronological arc and the central mystery. "
         "Compress repeated routine, retain decisive turning points, and make the ending emotionally and "
         "causally earned. The narration must stand alone and be natural for TTS. Return strict JSON only."},
        {"role": "user", "content": json.dumps({
            "story_bible": {key: bible.get(key, "") for key in
                            ("setting", "protagonist", "survival_rules", "tone_and_style", "continuity_notes")},
            "complete_100_day_outline": outline,
            "requirements": {
                "narration": "1050-1250 words, suitable for 8-10 minutes at 125-140 words per minute.",
                "visual_beats": "Provide 12-18 chronological visual beats, each grounded in the supplied events.",
                "structure": "Cold open, setup, escalating survival arc, midpoint reversal, final crisis, resolution or canonically unresolved ending.",
                "output": {"title": "Film title", "narration": "Complete voiceover narration",
                           "visual_beats": ["chronological visual beat"]}
            }
        }, ensure_ascii=False)}
    ])
    if cancelled():
        return
    script = _validate_script(result, 1050, 1250, "Long-form film")
    script.update({"project_id": project_id, "format": "long_form_8_to_10_minutes",
                   "source_days": expected})
    target_dir = _output_dir(project_id)
    target_dir.mkdir(parents=True, exist_ok=True)
    target = target_dir / "long-script.json"
    target.write_text(json.dumps(script, ensure_ascii=False, indent=2), encoding="utf-8")
    report_progress(95)


def read_editorial_script(project_id: str, batch: int | None = None) -> dict[str, Any] | None:
    target = (_output_dir(project_id) / f"batch-{batch:02d}" / "short-script.json"
              if batch is not None else _output_dir(project_id) / "long-script.json")
    if not target.is_file():
        return None
    try:
        data = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as error:
        raise EditorialError(f"Could not read saved editorial script: {error}") from error
    return data
