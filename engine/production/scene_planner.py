"""Structured, reviewable scene planning for narration-first production.

The planner asks Gemini for concrete visual direction but validates the result
locally and preserves the narration verbatim. It does not call any image/video
provider and therefore adds no generation cost.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable
from .cartoon_style import resolve_style

VISUAL_TYPES = {"stickman", "illustration", "map", "diagram", "environment"}
CAMERAS = {"wide", "medium", "close_up", "overhead", "tracking", "low_angle", "high_angle"}
GENERIC_MOTION = {
    "moves around", "moves", "movement", "something moves", "camera moves",
    "the scene moves", "moving", "motion", "none", "n/a", "na",
}
GENERIC_ACTION = {
    "does something", "action happens", "people move", "they move",
    "something happens", "standing", "stands", "none", "n/a", "na",
}


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _is_generic(value: str, phrases: set[str]) -> bool:
    normalised = re.sub(r"[^a-z0-9 ]+", "", value.lower())
    normalised = _normalise(normalised)
    return normalised in phrases or len(normalised.split()) < 3


def _extract_json(raw: str) -> dict[str, Any]:
    value = raw.strip()
    value = re.sub(r"^\s*```(?:json)?\s*", "", value, flags=re.I)
    value = re.sub(r"\s*```\s*$", "", value)
    start, end = value.find("{"), value.rfind("}")
    if start < 0 or end <= start:
        raise ValueError("Gemini did not return a JSON scene plan.")
    try:
        data = json.loads(value[start:end + 1])
    except json.JSONDecodeError as exc:
        raise ValueError(f"Gemini returned invalid scene-plan JSON: {exc}") from exc
    if not isinstance(data, dict):
        raise ValueError("Scene plan must be a JSON object.")
    return data


def build_scene_plan_prompt(blueprint: dict[str, Any]) -> str:
    scenes = blueprint.get("scenes", [])
    narration = "\n".join(
        f"[{scene['scene_id']}] {scene['narration']}" for scene in scenes
    )
    return f"""You are a professional vertical-video storyboard director for an English educational channel.
Create a visually specific storyboard for the supplied narration. Output ONLY valid JSON.
Do not rewrite, summarise, omit, reorder, or add narration. Every scene narration must be copied
verbatim from the supplied segments, and all segments together must preserve the exact original
narration in its original order.
Each scene must depict a distinct concrete beat. Avoid generic filler, repeated poses, generic
landscapes, and text-heavy frames. Describe visible physical actions and meaningful props.
For every scene return: scene_id, narration, visual_intent (specific visible shot description),
visual_type (one of stickman, illustration, map, diagram, environment), action, setting,
characters (array), props (array), composition, camera (one of wide, medium, close_up,
overhead, tracking, low_angle, high_angle), motion (specific physical or camera movement),
on_screen_text (short optional label, never narration), sound_cues (array from soft_whoosh,
mechanical_impact, cinematic_impact; may be empty), duration_seconds (positive number).
Action and motion must each describe a specific visible verb, subject, and result. Never write
generic phrases such as "moves around", "things happen", or "camera moves".
Use the same scene IDs and number of scenes as the input. Make shots varied while maintaining
consistent character design. For Brick World, character dialogue defaults to eye-level medium,
wide or close-up shots; use overhead only for large-area establishing shots (citywide congestion,
whole neighborhoods, broad geography), and depict the actual subject, not merely a talking figure.
Vary left/right three-quarter and frontal views between beats. No markdown fences.

TITLE: {blueprint.get('title', '')}
FORMAT: {blueprint.get('format', '')}
NARRATION SEGMENTS:
{narration}

JSON shape: {{"scenes":[{{"scene_id":"scene-001","narration":"exact text", ...}}]}}
"""


def validate_scene_plan(
    blueprint: dict[str, Any], raw: str, *, duration_limit: float = 60.0
) -> dict[str, Any]:
    data = _extract_json(raw)
    planned = data.get("scenes")
    original = blueprint.get("scenes", [])
    if not isinstance(planned, list) or len(planned) != len(original):
        raise ValueError("Scene plan must contain exactly the original number of scenes.")
    output = []
    total = 0.0
    for index, (source, scene) in enumerate(zip(original, planned), 1):
        if not isinstance(scene, dict):
            raise ValueError(f"Scene {index} is not an object.")
        if scene.get("scene_id") != source.get("scene_id"):
            raise ValueError(f"Scene {index} ID does not match the source blueprint.")
        if _normalise(str(scene.get("narration", ""))) != _normalise(str(source.get("narration", ""))):
            raise ValueError(f"Scene {index} changed its narration; narration must remain verbatim.")
        visual_type = scene.get("visual_type")
        camera = scene.get("camera")
        if visual_type not in VISUAL_TYPES:
            raise ValueError(f"Scene {index} has unsupported visual_type.")
        if camera not in CAMERAS:
            raise ValueError(f"Scene {index} has unsupported camera.")
        action = str(scene.get("action", "")).strip()
        setting = str(scene.get("setting", "")).strip()
        intent = str(scene.get("visual_intent", "")).strip()
        motion = str(scene.get("motion", "")).strip()
        if len(setting) < 8 or len(intent) < 8:
            raise ValueError(f"Scene {index} needs concrete action, setting, visual intent and motion.")
        if _is_generic(action, GENERIC_ACTION) or len(action) < 8:
            raise ValueError(f"Scene {index} needs a concrete action with a visible subject and result.")
        if _is_generic(motion, GENERIC_MOTION) or len(motion) < 8:
            raise ValueError(f"Scene {index} needs a concrete action and specific motion.")
        duration = float(scene.get("duration_seconds", 0))
        if duration <= 0:
            raise ValueError(f"Scene {index} duration must be positive.")
        total += duration
        # Style is an explicit production setting, never chosen arbitrarily
        # by the scene-planning model. Scene settings override blueprint settings.
        style_options={key:source.get(key,blueprint.get(key)) for key in
                       ("style_mode","style_controls","studio_backdrop","brick_world_set",
                        "brick_animation","brick_camera_motion","brick_traffic","brick_prop","brick_environment","brick_shot","brick_crowd","brick_interaction")
                       if key in source or key in blueprint}
        resolve_style(style_options)
        if style_options.get("style_mode")=="brick_world":
            from .brick_motion import options
            style_options.setdefault("brick_environment","rich")
            options(style_options)
        output.append({
            **source,
            **style_options,
            "visual_intent": intent[:500],
            "visual_type": visual_type,
            "action": action[:300],
            "setting": setting[:300],
            "characters": [str(x)[:100] for x in scene.get("characters", [])[:8]],
            "props": [str(x)[:100] for x in scene.get("props", [])[:12]],
            "composition": str(scene.get("composition", ""))[:300],
            "camera": camera,
            "motion": motion[:300],
            "on_screen_text": str(scene.get("on_screen_text", ""))[:48],
            "sound_cues": [x for x in scene.get("sound_cues", [])
                           if x in {"soft_whoosh", "mechanical_impact", "cinematic_impact"}],
            "duration_seconds": round(duration, 3),
        })
    if abs(total - float(blueprint.get("total_duration_seconds", total))) > max(1.0, total * 0.03):
        raise ValueError("Planned scene durations must stay close to the narration's estimated duration.")
    if blueprint.get("format") == "short" and total > duration_limit:
        raise ValueError("Planned Short exceeds 60 seconds. Shorten the script before planning visuals.")
    result = dict(blueprint)
    from .brick_director import prepare_scene
    result["scenes"] = [prepare_scene(s,production=True) for s in output]
    result["total_duration_seconds"] = round(total, 3)
    result["scene_plan_version"] = 1
    return result


def plan_scenes(blueprint: dict[str, Any], generate_text: Callable[[str], str]) -> dict[str, Any]:
    """Generate and validate a scene plan; no external visual generation is performed."""
    return validate_scene_plan(blueprint, generate_text(build_scene_plan_prompt(blueprint)))
