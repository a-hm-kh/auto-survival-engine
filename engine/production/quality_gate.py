"""Pre-export quality gates for the free local video production pipeline.

These checks are deterministic and intentionally fail closed: a short that exceeds
the platform limit or has invalid scene timing is not silently exported.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import Any


@dataclass(frozen=True)
class QualityReport:
    passed: bool
    errors: tuple[str, ...]
    warnings: tuple[str, ...]
    duration_seconds: float
    aspect_ratio: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def validate_production(
    blueprint: dict[str, Any],
    *,
    narration_duration: float,
    width: int = 1080,
    height: int = 1920,
    short_limit_seconds: float = 60.0,
) -> QualityReport:
    """Validate duration, frame geometry, scene timing and narration coverage."""
    errors: list[str] = []
    warnings: list[str] = []
    video_format = str(blueprint.get("format", ""))
    duration = float(narration_duration or 0)
    if video_format not in {"short", "long"}:
        errors.append("Unknown video format.")
    if duration <= 0:
        errors.append("Narration duration must be positive.")
    if video_format == "short":
        if width * 16 != height * 9:
            errors.append("Shorts must use a true 9:16 frame (for example 1080x1920).")
        if duration > short_limit_seconds + 0.05:
            errors.append(
                f"Short narration is {duration:.1f}s; the maximum is "
                f"{short_limit_seconds:.0f}s. Shorten the script or choose Long."
            )
    scenes = blueprint.get("scenes") or []
    if not scenes:
        errors.append("No storyboard scenes were found.")
    else:
        scene_total = 0.0
        narration_parts: list[str] = []
        scene_ids: set[str] = set()
        for index, scene in enumerate(scenes, 1):
            scene_id = str(scene.get("scene_id", ""))
            if not scene_id or scene_id in scene_ids:
                errors.append(f"Scene {index} has a missing or duplicate ID.")
            scene_ids.add(scene_id)
            segment = str(scene.get("narration", "")).strip()
            if not segment:
                errors.append(f"Scene {index} has no narration.")
            narration_parts.append(segment)
            seconds = float(scene.get("duration_seconds", 0) or 0)
            if seconds <= 0:
                errors.append(f"Scene {index} has invalid duration.")
            scene_total += seconds
        declared = float(blueprint.get("total_duration_seconds", scene_total) or 0)
        if abs(scene_total - declared) > 0.1:
            errors.append("Storyboard duration does not match the sum of its scenes.")
        if abs(scene_total - duration) > max(1.0, duration * 0.03):
            warnings.append("Scene timing differs from the generated narration; timing will be fitted during export.")
        if len(scenes) == 1 and duration > 20:
            warnings.append("A single scene spans a long narration; visual pacing may feel static.")
    return QualityReport(
        passed=not errors,
        errors=tuple(errors),
        warnings=tuple(warnings),
        duration_seconds=round(duration, 3),
        aspect_ratio=f"{width}:{height}",
    )
