from __future__ import annotations

import asyncio
from typing import Any

from app import database
from app.providers import chat_json
from app.analytics_learning import build_learning_brief


class StoryGenerationError(RuntimeError):
    pass


async def generate_story_batch(
    job: dict[str, Any],
    report_progress,
    cancelled,
) -> None:
    payload = job.get("payload", {})
    if isinstance(payload, str):
        import json
        payload = json.loads(payload)
    project_id = payload.get("project_id")
    batch_number = payload.get("batch_number")
    if not project_id or not isinstance(batch_number, int) or not 1 <= batch_number <= 10:
        raise StoryGenerationError("Job payload must contain project_id and batch_number (1-10).")

    bible = database.fetch_story_bible(project_id)
    if bible is None:
        raise StoryGenerationError("Save the project's Story Bible before generating a batch.")
    existing = database.fetch_story_days(project_id)
    start_day = (batch_number - 1) * 10 + 1
    end_day = start_day + 9
    previous = [day for day in existing if day["day_number"] < start_day]
    previous_context = [
        {
            "day": day["day_number"],
            "title": day["title"],
            "ending": day["narration"][-500:],
        }
        for day in previous[-5:]
    ]
    missing = [
        day for day in range(start_day, end_day + 1)
        if not any(item["day_number"] == day for item in existing)
    ]
    if not missing:
        raise StoryGenerationError(
            f"Batch {batch_number} already has all ten days. Edit or remove drafts before regenerating."
        )

    system = (
        "You are the lead writer for a grounded, cinematic survival documentary-style YouTube story. "
        "Write in English, address the viewer in second person ('you'), and obey the supplied Story Bible. "
        "Avoid supernatural explanations unless the Bible explicitly allows them. Track resources, injuries, "
        "weather, travel time, and cause-and-effect realistically. Each day must advance one connected story, "
        "with escalating but plausible problems and a small unresolved mystery. Do not contradict prior days. "
        "Return strict JSON only, no markdown."
    )
    learning_brief = None
    if payload.get("use_learning_brief") is True:
        try:
            learning_brief = build_learning_brief()
        except RuntimeError as exc:
            raise StoryGenerationError(str(exc)) from exc

    prompt = {
        "learning_brief": learning_brief,
        "story_bible": {
            key: bible[key]
            for key in ("setting", "protagonist", "survival_rules", "tone_and_style", "continuity_notes")
        },
        "previous_days_context": previous_context,
        "batch_number": batch_number,
        "days_to_generate": missing,
        "requirements": {
            "narration": "120-180 words per day, natural voiceover-ready English, second person.",
            "visual_prompts": "3 distinct cinematic image prompts per day. Keep protagonist and visual continuity consistent.",
            "format": {
                "days": [
                    {
                        "day_number": 1,
                        "title": "Short evocative title",
                        "narration": "Narration text",
                        "visual_prompts": ["Prompt 1", "Prompt 2", "Prompt 3"]
                    }
                ],
                "continuity_update": "A concise factual update for the Story Bible continuity notes."
            },
            "rules": [
                "Return exactly one object per requested day and no extra days.",
                "Use the actual requested day_number values.",
                "No repeated plot beats or generic filler.",
                "Preserve physical constraints and inventory continuity.",
                "Never invent certainty around the central mystery."
            ]
        }
    }
    result = await chat_json([
        {"role": "system", "content": system},
        {"role": "user", "content": __import__("json").dumps(prompt, ensure_ascii=False)},
    ])
    days = result.get("days")
    if not isinstance(days, list):
        raise StoryGenerationError("Model JSON must include a 'days' array.")
    by_number = {item.get("day_number"): item for item in days if isinstance(item, dict)}
    if set(by_number) != set(missing):
        raise StoryGenerationError(
            f"Model returned day numbers {sorted(str(x) for x in by_number)}; expected {missing}. Retry."
        )

    for index, day_number in enumerate(missing):
        if cancelled():
            return
        item = by_number[day_number]
        title = item.get("title")
        narration = item.get("narration")
        prompts = item.get("visual_prompts")
        if not isinstance(title, str) or not title.strip():
            raise StoryGenerationError(f"Day {day_number} has no valid title.")
        if not isinstance(narration, str) or len(narration.strip()) < 100:
            raise StoryGenerationError(f"Day {day_number} narration is too short or invalid.")
        if not isinstance(prompts, list) or len(prompts) < 2 or not all(
            isinstance(value, str) and value.strip() for value in prompts
        ):
            raise StoryGenerationError(f"Day {day_number} needs at least two visual prompts.")
        database.save_story_day(
            project_id, day_number, title, narration, prompts[:8], status="review"
        )
        report_progress(int(((index + 1) / len(missing)) * 95))
        await asyncio.sleep(0)

    update = result.get("continuity_update")
    if isinstance(update, str) and update.strip():
        combined = (bible.get("continuity_notes", "").strip() + "\n" + update.strip()).strip()
        database.save_story_bible(project_id, {**bible, "continuity_notes": combined[-20000:]})
