from __future__ import annotations

import re
from typing import Any


_STYLE_BIBLE = (
    "Cinematic documentary realism, coherent natural lighting, restrained color grading, "
    "credible materials and anatomy, physically plausible environments, consistent visual language."
)

_NEGATIVE = (
    "No text, lettering, captions, logos, watermarks, borders, split-screen, collage, "
    "unnecessary extra people, distorted anatomy, duplicated objects, impossible geometry."
)

_SCENE_RULES = [
    ("weather", ("rain", "storm", "snow", "wind", "fog", "lightning", "weather"), "wide environmental establishing shot", "environmental scale and atmosphere"),
    ("water", ("river", "water", "lake", "ocean", "stream", "flood", "shore"), "wide-to-medium environmental shot", "water movement and surrounding terrain"),
    ("fire", ("fire", "flame", "campfire", "burn", "smoke", "ember"), "medium close-up detail shot", "firelight, texture and safe spatial context"),
    ("vehicle", ("car", "truck", "vehicle", "engine", "wheel", "road", "driving"), "three-quarter medium shot", "vehicle silhouette and readable surroundings"),
    ("person", ("person", "man", "woman", "hands", "face", "survivor", "worker", "character"), "medium human-centered shot", "natural posture, hands and facial proportions"),
    ("tool", ("knife", "tool", "rope", "shelter", "tent", "equipment", "build", "repair"), "close-up practical detail shot", "hands, tool and task relationship"),
    ("food", ("food", "cook", "meal", "eat", "firewood", "ingredient"), "close-up texture shot", "food detail with believable scale"),
    ("landscape", ("forest", "mountain", "desert", "valley", "cave", "wilderness", "landscape"), "wide establishing shot", "depth, foreground and environmental scale"),
]


def _tokens(text: str) -> set[str]:
    return set(re.findall(r"[a-z0-9]+", text.lower()))


def build_visual_direction(visual_beats: list[str], title: str = "") -> dict[str, Any]:
    """Create a deterministic per-scene visual brief; this is direction metadata, not image generation."""
    if not isinstance(visual_beats, list) or not 5 <= len(visual_beats) <= 10:
        raise ValueError("Visual direction requires 5-10 non-empty scene descriptions.")
    if not all(isinstance(beat, str) and beat.strip() for beat in visual_beats):
        raise ValueError("Every visual beat must be a non-empty string.")

    scenes = []
    for index, beat in enumerate(visual_beats, start=1):
        words = _tokens(beat)
        selected = next(
            ((name, framing, focus) for name, keywords, framing, focus in _SCENE_RULES
             if words.intersection(keywords)),
            ("general", "medium-wide cinematic shot", "one clear focal action and readable context"),
        )
        category, framing, focus = selected
        movement = ("slow push-in" if index % 3 == 1 else
                    "gentle lateral drift" if index % 3 == 2 else "slow pull-back")
        composition = (
            "foreground anchor, clear subject separation, layered background"
            if index % 2 else "off-center subject, negative space, environmental context"
        )
        scenes.append({
            "scene_index": index,
            "description": beat.strip(),
            "scene_type": category,
            "shot_framing": framing,
            "visual_focus": focus,
            "composition": composition,
            "camera_movement": movement,
            "prompt": (
                f"{_STYLE_BIBLE} Scene: {beat.strip()}. "
                f"Framing: {framing}. Focus: {focus}. Composition: {composition}. "
                f"Camera language: {movement}. Maintain a consistent visual style across the full sequence. "
                f"{_NEGATIVE}"
            ),
        })
    return {
        "version": 1,
        "title_context": title.strip(),
        "style_bible": _STYLE_BIBLE,
        "negative_prompt": _NEGATIVE,
        "scene_count": len(scenes),
        "scenes": scenes,
        "limitations": (
            "Rule-based visual direction from scene text; it does not guarantee identity continuity, "
            "shot correctness, or semantic image accuracy. Human review remains required."
        ),
    }
