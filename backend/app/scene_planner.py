from __future__ import annotations

import re
from typing import Any


def _sentences(text: str) -> list[str]:
    parts = [part.strip() for part in re.split(r"(?<=[.!?])\s+", text.strip()) if part.strip()]
    return parts or ([text.strip()] if text.strip() else [])


def _shot_type(prompt: str) -> str:
    value = prompt.lower()
    if any(word in value for word in ("close-up", "close up", "macro", "detail")):
        return "close-up"
    if any(word in value for word in ("wide", "establishing", "panorama", "landscape")):
        return "wide"
    if any(word in value for word in ("overhead", "top-down", "bird's-eye")):
        return "overhead"
    if re.search(r"\\bpov\\b", value) or any(word in value for word in ("first-person", "point of view")):
        return "POV"
    return "medium"


def _sound_cue(text: str) -> str:
    value = text.lower()
    for words, cue in [
        (("thunder", "storm", "rain", "downpour"), "rain"),
        (("fire", "flame", "burn", "smoke", "campfire"), "fire"),
        (("footstep", "walk", "boots", "run", "running"), "steps"),
        (("river", "water", "creek", "ocean", "splash"), "water"),
        (("wind", "gust", "blizzard", "snow", "howl"), "wind"),
        (("crash", "impact", "slam", "break", "shatter"), "impact"),
        (("heartbeat", "panic", "fear", "pulse"), "heartbeat"),
        (("radio", "signal", "static", "transmission"), "radio_static"),
    ]:
        if any(word in value for word in words):
            return cue
    return "low_ambient"


def _split_sentences(sentences: list[str], count: int) -> list[str]:
    count = max(1, min(count, len(sentences)))
    groups: list[list[str]] = [[] for _ in range(count)]
    for index, sentence in enumerate(sentences):
        group_index = min(count - 1, index * count // len(sentences))
        groups[group_index].append(sentence)
    return [" ".join(group) for group in groups]


def build_scene_plan(day: dict[str, Any]) -> dict[str, Any]:
    prompts = [str(item).strip() for item in day.get("visual_prompts", []) if str(item).strip()]
    if not prompts:
        raise ValueError("This story day has no visual prompts. Add at least one visual prompt first.")
    sentences = _sentences(str(day.get("narration", "")))
    if not sentences:
        raise ValueError("This story day has no narration.")
    count = min(len(prompts), len(sentences), 12)
    selected_prompts = prompts[:count]
    narration_groups = _split_sentences(sentences, count)
    scenes = []
    for index, (prompt, narration) in enumerate(zip(selected_prompts, narration_groups), start=1):
        words = len(narration.split())
        duration = round(max(3.0, min(18.0, words / 2.45)), 1)
        scenes.append({
            "scene_id": f"day-{int(day['day_number']):03d}-shot-{index:02d}",
            "scene_number": index,
            "shot_type": _shot_type(prompt),
            "narration_segment": narration,
            "visual_prompt": prompt,
            "duration_seconds": duration,
            "sound_cue": _sound_cue(narration + " " + prompt),
            "transition": "dissolve" if index == 1 else "cut",
            "asset_status": "pending",
        })
    return {
        "day_number": int(day["day_number"]),
        "title": str(day.get("title", "")),
        "status": str(day.get("status", "")),
        "estimated_duration_seconds": round(sum(item["duration_seconds"] for item in scenes), 1),
        "scene_count": len(scenes),
        "scenes": scenes,
    }
