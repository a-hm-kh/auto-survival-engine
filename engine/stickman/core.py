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
class FaceExpression:
    """Procedural face state; gaze offsets and mouth opening are normalized."""
    emotion: str = "neutral"
    gaze_x: float = 0.0
    gaze_y: float = 0.0
    mouth_open: float = 0.0

    def validate(self) -> None:
        if self.emotion not in {"neutral", "happy", "sad", "angry", "surprised", "fearful"}:
            raise ValidationError(f"Unsupported facial expression: {self.emotion}")
        if not all(math.isfinite(v) for v in (self.gaze_x, self.gaze_y, self.mouth_open)):
            raise ValidationError("Face expression values must be finite")
        if abs(self.gaze_x) > 1 or abs(self.gaze_y) > 1 or not 0 <= self.mouth_open <= 1:
            raise ValidationError("Face gaze must be within [-1, 1] and mouth_open within [0, 1]")


@dataclass(frozen=True)
class ExpressionClip:
    """Timed facial-expression keyframes using seconds from clip start."""
    duration: float
    keyframes: Sequence[tuple[float, FaceExpression]]

    def validate(self) -> None:
        if not math.isfinite(self.duration) or self.duration <= 0 or not self.keyframes:
            raise ValidationError("Expression clip needs positive finite duration and keyframes")
        previous = -1.0
        for timestamp, expression in self.keyframes:
            if not math.isfinite(timestamp) or timestamp < previous or not 0 <= timestamp <= self.duration:
                raise ValidationError("Expression keyframes must be sorted and inside clip duration")
            expression.validate()
            previous = timestamp

    def sample(self, timestamp: float) -> FaceExpression:
        self.validate()
        t = min(max(float(timestamp), 0.0), self.duration)
        if t <= self.keyframes[0][0]:
            return self.keyframes[0][1]
        for (ta, ea), (tb, eb) in zip(self.keyframes, self.keyframes[1:]):
            if ta <= t <= tb:
                amount = 0.0 if tb == ta else (t - ta) / (tb - ta)
                amount = amount * amount * (3 - 2 * amount)
                emotion = ea.emotion if amount < 0.5 else eb.emotion
                return FaceExpression(
                    emotion=emotion,
                    gaze_x=ea.gaze_x + (eb.gaze_x - ea.gaze_x) * amount,
                    gaze_y=ea.gaze_y + (eb.gaze_y - ea.gaze_y) * amount,
                    mouth_open=ea.mouth_open + (eb.mouth_open - ea.mouth_open) * amount,
                )
        return self.keyframes[-1][1]


@dataclass(frozen=True)
class SceneActor:
    actor_id: str
    pose: Pose
    x: float = 0.0
    y: float = 0.0
    scale: float = 1.0
    style: CharacterStyle = field(default_factory=CharacterStyle)
    expression: FaceExpression = field(default_factory=FaceExpression)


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
        actor.expression.validate()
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
        face = actor.expression
        eye_y = head_y - radius * 0.12 + face.gaze_y * radius * 0.18
        eye_dx = radius * 0.34
        eye_r = max(1.2, radius * 0.075)
        eye_fill = escape(style.stroke)
        if face.emotion == "surprised":
            eye_r *= 1.45
        if face.emotion == "fearful":
            eye_r *= 1.25
        for eye_x in (head_x - eye_dx, head_x + eye_dx):
            parts.append(
                f'<circle cx="{eye_x + face.gaze_x * radius * 0.18:.2f}" '
                f'cy="{eye_y:.2f}" r="{eye_r:.2f}" fill="{eye_fill}" stroke="none" />'
            )
        mouth_y = head_y + radius * 0.42
        mouth_half = radius * 0.24
        if face.emotion == "happy":
            parts.append(
                f'<path d="M {head_x-mouth_half:.2f} {mouth_y-radius*0.04:.2f} '
                f'Q {head_x:.2f} {mouth_y+radius*0.34:.2f} '
                f'{head_x+mouth_half:.2f} {mouth_y-radius*0.04:.2f}" '
                f'fill="none" stroke="{eye_fill}" stroke-width="{style.stroke_width*0.65:.2f}" />'
            )
        elif face.emotion == "sad":
            parts.append(
                f'<path d="M {head_x-mouth_half:.2f} {mouth_y+radius*0.12:.2f} '
                f'Q {head_x:.2f} {mouth_y-radius*0.18:.2f} '
                f'{head_x+mouth_half:.2f} {mouth_y+radius*0.12:.2f}" '
                f'fill="none" stroke="{eye_fill}" stroke-width="{style.stroke_width*0.65:.2f}" />'
            )
        elif face.emotion == "angry":
            parts.append(
                f'<path d="M {head_x-mouth_half:.2f} {eye_y-radius*0.42:.2f} l {radius*0.2:.2f} {radius*0.1:.2f} '
                f'M {head_x+mouth_half:.2f} {eye_y-radius*0.42:.2f} l {-radius*0.2:.2f} {radius*0.1:.2f}" '
                f'fill="none" stroke="{eye_fill}" stroke-width="{style.stroke_width*0.75:.2f}" />'
            )
            parts.append(f'<path d="M {head_x-mouth_half:.2f} {mouth_y:.2f} L {head_x+mouth_half:.2f} {mouth_y:.2f}" stroke="{eye_fill}" stroke-width="{style.stroke_width*0.65:.2f}" />')
        elif face.emotion == "surprised" or face.emotion == "fearful" or face.mouth_open > 0:
            mouth_rx = max(2.0, mouth_half * (0.45 + face.mouth_open * 0.35))
            mouth_ry = max(2.0, radius * (0.04 + face.mouth_open * 0.22))
            parts.append(f'<ellipse cx="{head_x:.2f}" cy="{mouth_y:.2f}" rx="{mouth_rx:.2f}" ry="{mouth_ry:.2f}" fill="{eye_fill}" stroke="none" />')
        else:
            parts.append(f'<path d="M {head_x-mouth_half:.2f} {mouth_y:.2f} L {head_x+mouth_half:.2f} {mouth_y:.2f}" stroke="{eye_fill}" stroke-width="{style.stroke_width*0.65:.2f}" />')
        parts.append("</g>")
    parts.append("</svg>")
    return "".join(parts)
