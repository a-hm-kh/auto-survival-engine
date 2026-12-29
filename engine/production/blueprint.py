"""Turn a narration script into a validated, editable scene blueprint.

This is a deterministic MVP planner: it preserves narration verbatim and proposes
visual directions from explicit user notes and lightweight topic cues. It does
not pretend to replace editorial review or an LLM research workflow.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass
import json
import re
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class SceneBeat:
    scene_id: str
    order: int
    narration: str
    visual_intent: str
    visual_type: str
    suggested_assets: tuple[str, ...]
    camera: str
    on_screen_text: str
    sound_cues: tuple[str, ...]
    duration_seconds: float


@dataclass(frozen=True)
class SceneBlueprint:
    schema_version: int
    title: str
    language: str
    format: str
    total_duration_seconds: float
    scenes: tuple[SceneBeat, ...]

    def validate(self) -> None:
        if self.schema_version != 1:
            raise ValueError("Unsupported scene blueprint schema version")
        if not self.title.strip() or self.format not in {"short", "long"}:
            raise ValueError("A title and valid format (short/long) are required")
        if not self.scenes:
            raise ValueError("The script must produce at least one scene")
        ids: set[str] = set()
        for index, scene in enumerate(self.scenes, 1):
            if scene.order != index or scene.scene_id in ids:
                raise ValueError("Scene order must be sequential and IDs unique")
            ids.add(scene.scene_id)
            if not scene.narration.strip() or scene.duration_seconds <= 0:
                raise ValueError("Every scene needs narration and positive duration")
            if scene.visual_type not in {"stickman", "illustration", "map", "diagram", "environment"}:
                raise ValueError(f"Unsupported visual type: {scene.visual_type}")
        if abs(sum(s.duration_seconds for s in self.scenes) - self.total_duration_seconds) > 0.02:
            raise ValueError("Blueprint duration does not match its scene durations")

    def to_dict(self) -> dict[str, Any]:
        self.validate()
        return asdict(self)


def _sentences(text: str) -> list[str]:
    cleaned = re.sub(r"\s+", " ", text).strip()
    if not cleaned:
        return []
    # Keep common abbreviations from splitting where practical.
    parts = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9\"'])", cleaned)
    return [part.strip() for part in parts if part.strip()]


def _group_sentences(sentences: list[str], target_words: int) -> list[str]:
    groups: list[str] = []
    current: list[str] = []
    count = 0
    for sentence in sentences:
        words = len(sentence.split())
        if current and count + words > target_words:
            groups.append(" ".join(current))
            current, count = [], 0
        current.append(sentence)
        count += words
    if current:
        groups.append(" ".join(current))
    return groups


def _visual_for(text: str, explicit_visual: str = "") -> tuple[str, str, tuple[str, ...], tuple[str, ...]]:
    source = (explicit_visual + " " + text).lower()
    cues: list[str] = []
    assets: list[str] = []
    visual_type = "illustration"
    if any(k in source for k in ("map", "route", "journey", "sailed", "voyage", "island", "ocean", "continent")):
        visual_type = "map"
        assets.extend(("historical_map", "route_line", "ship"))
        cues.append("soft_whoosh")
    if any(k in source for k in ("tower", "eiffel", "castle", "building", "city", "bridge", "fort", "cathedral", "port", "harbor")):
        visual_type = "environment"
        assets.extend(("landmark", "historic_city"))
    if "eiffel" in source:
        assets.append("eiffel_tower")
    if any(k in source for k in ("bridge", "castle", "fort", "cathedral")):
        assets.append("historic_structure")
    if any(k in source for k in ("ship", "ships", "sailing", "sail", "vessel")):
        assets.append("ship")
    if "waterwheel" in source:
        visual_type = "diagram"
        assets.append("waterwheel")
    if "dam" in source:
        visual_type = "diagram"
        assets.append("dam")
    if any(k in source for k in ("machine", "engine", "dam", "waterwheel", "invention", "built", "construction", "mechanism")):
        visual_type = "diagram"
        assets.extend(("mechanism", "construction_detail"))
        cues.append("mechanical_impact")
    if any(k in source for k in ("war", "battle", "explosion", "crash", "disaster", "storm")):
        cues.append("cinematic_impact")
    if any(k in source for k in ("he thought", "she said", "they discovered", "he discovered", "people", "crew", "explorer")):
        assets.append("stickman_character")
        if visual_type == "illustration":
            visual_type = "stickman"
    if not assets:
        assets.append("story_illustration")
    # Stable de-duplication keeps prompts tidy.
    return visual_type, explicit_visual.strip() or text[:180], tuple(dict.fromkeys(assets)), tuple(dict.fromkeys(cues))


def build_blueprint(
    title: str,
    narration: str,
    *,
    video_format: str = "short",
    words_per_scene: int | None = None,
    visuals: list[str] | None = None,
    words_per_minute: int = 145,
) -> SceneBlueprint:
    """Create scene beats while preserving every narration word in order."""
    if video_format not in {"short", "long"}:
        raise ValueError("video_format must be 'short' or 'long'")
    if words_per_minute < 80 or words_per_minute > 220:
        raise ValueError("words_per_minute must be between 80 and 220")
    if words_per_scene is None:
        words_per_scene = 24 if video_format == "short" else 38
    if words_per_scene < 5:
        raise ValueError("words_per_scene must be at least 5")
    sentences = _sentences(narration)
    groups = _group_sentences(sentences, words_per_scene)
    if not groups:
        raise ValueError("Narration is empty")
    visuals = visuals or []
    beats: list[SceneBeat] = []
    for index, segment in enumerate(groups, 1):
        explicit = visuals[index - 1] if index <= len(visuals) else ""
        kind, intent, assets, cues = _visual_for(segment, explicit)
        word_count = len(segment.split())
        duration = max(2.0, word_count / words_per_minute * 60.0)
        title_text = " ".join(segment.split()[:7]).rstrip(".,!?;:")
        beats.append(SceneBeat(
            scene_id=f"scene-{index:03d}",
            order=index,
            narration=segment,
            visual_intent=intent,
            visual_type=kind,
            suggested_assets=assets,
            camera="wide" if index == 1 else ("close_up" if word_count < 18 else "medium"),
            on_screen_text=title_text[:64],
            sound_cues=cues,
            duration_seconds=round(duration, 3),
        ))
    result = SceneBlueprint(
        schema_version=1,
        title=title.strip(),
        language="en",
        format=video_format,
        total_duration_seconds=round(sum(s.duration_seconds for s in beats), 3),
        scenes=tuple(beats),
    )
    result.validate()
    return result


def build_from_file(script_path: str | Path, output_path: str | Path, **options: Any) -> SceneBlueprint:
    payload = json.loads(Path(script_path).read_text(encoding="utf-8"))
    blueprint = build_blueprint(
        payload["title"], payload["narration"],
        video_format=payload.get("format", "short"),
        words_per_scene=payload.get("words_per_scene"),
        visuals=payload.get("visuals"),
        **options,
    )
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    Path(output_path).write_text(
        json.dumps(blueprint.to_dict(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    return blueprint
