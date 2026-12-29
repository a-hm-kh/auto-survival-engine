"""Small, dependency-free 2D Stickman rig and SVG frame renderer.

Coordinates are expressed in canvas pixels. A pose is a mapping of named joint
points. The renderer deliberately keeps geometry deterministic and renders one
SVG frame at a time; video encoding is a later pipeline concern.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
import math
from typing import Mapping, Sequence

REQUIRED_JOINTS = (
    "head", "neck", "shoulder_l", "elbow_l", "wrist_l",
    "shoulder_r", "elbow_r", "wrist_r", "hip",
    "knee_l", "ankle_l", "knee_r", "ankle_r",
)


class ValidationError(ValueError):
    """Raised when a scene or pose cannot be rendered safely."""


@dataclass(frozen=True)
class Pose:
    joints: Mapping[str, tuple[float, float]]

    def validate(self) -> None:
        missing = [joint for joint in REQUIRED_JOINTS if joint not in self.joints]
        if missing:
            raise ValidationError(f"Pose is missing joints: {', '.join(missing)}")
        for name, point in self.joints.items():
            if len(point) != 2 or not all(math.isfinite(float(v)) for v in point):
                raise ValidationError(f"Joint '{name}' must have two finite coordinates")


@dataclass(frozen=True)
class CharacterStyle:
    stroke: str = "#171717"
    stroke_width: float = 5.0
    head_radius: float = 16.0
    accent: str = "#e0a526"
    fill: str = "none"

    def validate(self) -> None:
        if not math.isfinite(self.stroke_width) or self.stroke_width <= 0:
            raise ValidationError("stroke_width must be positive and finite")
        if not math.isfinite(self.head_radius) or self.head_radius <= 0:
            raise ValidationError("head_radius must be positive and finite")


@dataclass(frozen=True)
class MotionClip:
    """Keyframes are (seconds_from_clip_start, pose) pairs."""
    duration: float
    keyframes: Sequence[tuple[float, Pose]]

    def validate(self) -> None:
        if not math.isfinite(self.duration) or self.duration <= 0:
            raise ValidationError("Motion duration must be positive and finite")
        if len(self.keyframes) < 1:
            raise ValidationError("Motion clip requires at least one keyframe")
        previous = -1.0
        for timestamp, pose in self.keyframes:
            if not math.isfinite(timestamp) or timestamp < 0 or timestamp > self.duration:
                raise ValidationError("Keyframe timestamp is outside clip duration")
            if timestamp < previous:
                raise ValidationError("Keyframes must be sorted by timestamp")
            previous = timestamp
            pose.validate()

    def sample(self, timestamp: float) -> Pose:
        self.validate()
        t = min(max(float(timestamp), 0.0), self.duration)
        if t <= self.keyframes[0][0]:
            return self.keyframes[0][1]
        for (ta, pa), (tb, pb) in zip(self.keyframes, self.keyframes[1:]):
            if ta <= t <= tb:
                span = tb - ta
                amount = 0.0 if span == 0 else (t - ta) / span
                amount = amount * amount * (3.0 - 2.0 * amount)
                return interpolate_pose(pa, pb, amount)
        return self.keyframes[-1][1]


def interpolate_pose(start: Pose, end: Pose, amount: float) -> Pose:
    start.validate()
    end.validate()
    if set(start.joints) != set(end.joints):
        raise ValidationError("Cannot interpolate poses with different joint sets")
    t = min(max(float(amount), 0.0), 1.0)
    return Pose({
        name: (
            start.joints[name][0] + (end.joints[name][0] - start.joints[name][0]) * t,
            start.joints[name][1] + (end.joints[name][1] - start.joints[name][1]) * t,
        )
        for name in start.joints
    })


@dataclass(frozen=True)
class SceneActor:
    actor_id: str
    pose: Pose
    x: float = 0.0
    y: float = 0.0
    scale: float = 1.0
    style: CharacterStyle = field(default_factory=CharacterStyle)


@dataclass(frozen=True)
class Scene:
    width: int
    height: int
    background: str = "#ffffff"
    actors: Sequence[SceneActor] = field(default_factory=tuple)


def validate_scene(scene: Scene) -> None:
    if scene.width <= 0 or scene.height <= 0:
        raise ValidationError("Scene width and height must be positive")
    if not scene.actors:
        raise ValidationError("Scene must contain at least one actor")
    seen: set[str] = set()
    for actor in scene.actors:
        if not actor.actor_id.strip() or actor.actor_id in seen:
            raise ValidationError("Actor IDs must be non-empty and unique")
        seen.add(actor.actor_id)
        actor.pose.validate()
        actor.style.validate()
        if not all(math.isfinite(v) for v in (actor.x, actor.y, actor.scale)) or actor.scale <= 0:
            raise ValidationError(f"Actor '{actor.actor_id}' has invalid transform")


def _point(actor: SceneActor, point: tuple[float, float]) -> tuple[float, float]:
    return actor.x + point[0] * actor.scale, actor.y + point[1] * actor.scale


def _line(a: tuple[float, float], b: tuple[float, float], style: CharacterStyle) -> str:
    return (
        f'<line x1="{a[0]:.2f}" y1="{a[1]:.2f}" x2="{b[0]:.2f}" '
        f'y2="{b[1]:.2f}" stroke="{escape(style.stroke)}" '
        f'stroke-width="{style.stroke_width:.2f}" stroke-linecap="round" />'
    )


def render_svg(scene: Scene) -> str:
    """Render a single deterministic SVG frame from a validated scene."""
    validate_scene(scene)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{scene.width}" '
        f'height="{scene.height}" viewBox="0 0 {scene.width} {scene.height}">',
        f'<rect width="100%" height="100%" fill="{escape(scene.background)}" />',
    ]
    for actor in scene.actors:
        p = {name: _point(actor, xy) for name, xy in actor.pose.joints.items()}
        style = actor.style
        parts.append(f'<g id="{escape(actor.actor_id)}" fill="none">')
        parts.append(_line(p["neck"], p["hip"], style))
        parts.append(_line(p["head"], p["neck"], style))
        for side in ("l", "r"):
            parts.append(_line(p[f"shoulder_{side}"], p[f"elbow_{side}"], style))
            parts.append(_line(p[f"elbow_{side}"], p[f"wrist_{side}"], style))
        for side in ("l", "r"):
            parts.append(_line(p["hip"], p[f"knee_{side}"], style))
            parts.append(_line(p[f"knee_{side}"], p[f"ankle_{side}"], style))
        head_x, head_y = p["head"]
        radius = style.head_radius * actor.scale
        parts.append(
            f'<circle cx="{head_x:.2f}" cy="{head_y:.2f}" r="{radius:.2f}" '
            f'stroke="{escape(style.stroke)}" stroke-width="{style.stroke_width:.2f}" '
            f'fill="{escape(style.fill)}" />'
        )
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)
