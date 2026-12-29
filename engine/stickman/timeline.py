"""Timestamp-based multi-actor scene timeline and SVG frame sampler."""
from __future__ import annotations

from dataclasses import dataclass, field
from html import escape
import math
from typing import Sequence

from .core import (
    CharacterStyle, ExpressionClip, FaceExpression, MotionClip, Pose, Scene, SceneActor, ValidationError,
    render_svg,
)


@dataclass(frozen=True)
class CameraKeyframe:
    time: float
    x: float = 0.0
    y: float = 0.0
    zoom: float = 1.0


@dataclass(frozen=True)
class CameraTrack:
    keyframes: Sequence[CameraKeyframe]

    def validate(self, duration: float) -> None:
        if not self.keyframes:
            raise ValidationError("Camera track requires at least one keyframe")
        previous = -1.0
        for frame in self.keyframes:
            if not all(math.isfinite(v) for v in (frame.time, frame.x, frame.y, frame.zoom)):
                raise ValidationError("Camera keyframe values must be finite")
            if frame.time < 0 or frame.time > duration or frame.time < previous:
                raise ValidationError("Camera keyframes must be sorted and inside the timeline")
            if frame.zoom <= 0:
                raise ValidationError("Camera zoom must be positive")
            previous = frame.time

    def sample(self, time: float) -> CameraKeyframe:
        if time <= self.keyframes[0].time:
            return self.keyframes[0]
        for a, b in zip(self.keyframes, self.keyframes[1:]):
            if a.time <= time <= b.time:
                span = b.time - a.time
                t = 0.0 if span == 0 else (time - a.time) / span
                t = t * t * (3 - 2 * t)
                return CameraKeyframe(
                    time=time,
                    x=a.x + (b.x - a.x) * t,
                    y=a.y + (b.y - a.y) * t,
                    zoom=a.zoom + (b.zoom - a.zoom) * t,
                )
        return self.keyframes[-1]


@dataclass(frozen=True)
class ActorTrack:
    actor_id: str
    clip: MotionClip
    start: float = 0.0
    duration: float | None = None
    x: float = 0.0
    y: float = 0.0
    scale: float = 1.0
    style: CharacterStyle = field(default_factory=CharacterStyle)
    loop: bool = False
    expression: FaceExpression = field(default_factory=FaceExpression)
    expression_clip: ExpressionClip | None = None

    def resolved_duration(self) -> float:
        return self.clip.duration if self.duration is None else self.duration

    def validate(self, timeline_duration: float) -> None:
        self.clip.validate()
        duration = self.resolved_duration()
        if not self.actor_id.strip():
            raise ValidationError("Actor track ID cannot be empty")
        if not all(math.isfinite(v) for v in (self.start, duration, self.x, self.y, self.scale)):
            raise ValidationError(f"Actor '{self.actor_id}' has non-finite timing or transform")
        if self.start < 0 or duration <= 0 or self.start + duration > timeline_duration + 1e-9:
            raise ValidationError(f"Actor '{self.actor_id}' is outside timeline duration")
        if self.scale <= 0:
            raise ValidationError(f"Actor '{self.actor_id}' scale must be positive")
        self.style.validate()
        self.expression.validate()
        if self.expression_clip is not None:
            self.expression_clip.validate()
            if self.expression_clip.duration > duration + 1e-9:
                raise ValidationError(f"Actor '{self.actor_id}' expression clip exceeds actor duration")

    def sample_expression(self, time: float) -> FaceExpression:
        if self.expression_clip is None:
            return self.expression
        local = min(max(time - self.start, 0.0), self.expression_clip.duration)
        return self.expression_clip.sample(local)

    def sample(self, time: float) -> Pose | None:
        end = self.start + self.resolved_duration()
        if time < self.start or time > end:
            return None
        local = max(0.0, time - self.start)
        if self.loop:
            local %= self.clip.duration
        else:
            local = min(local, self.clip.duration)
        return self.clip.sample(local)


@dataclass(frozen=True)
class Prop:
    prop_id: str
    kind: str
    x: float
    y: float
    width: float = 40.0
    height: float = 40.0
    fill: str = "#e0a526"
    stroke: str = "#171717"
    text: str = ""
    start: float = 0.0
    end: float | None = None

    def validate(self, timeline_duration: float) -> None:
        if not self.prop_id.strip():
            raise ValidationError("Prop ID cannot be empty")
        if self.kind not in {"rect", "circle", "line", "text"}:
            raise ValidationError(f"Unsupported prop kind: {self.kind}")
        values = (self.x, self.y, self.width, self.height, self.start)
        if not all(math.isfinite(v) for v in values):
            raise ValidationError(f"Prop '{self.prop_id}' has non-finite values")
        # A line's width/height are signed endpoint offsets, so negative values
        # are valid for diagonals that rise or travel left.
        if (self.kind != "line" and (self.width < 0 or self.height < 0)) or self.start < 0:
            raise ValidationError(f"Prop '{self.prop_id}' has invalid dimensions or start")
        end = timeline_duration if self.end is None else self.end
        if not math.isfinite(end) or end < self.start or end > timeline_duration:
            raise ValidationError(f"Prop '{self.prop_id}' has invalid visibility interval")


@dataclass(frozen=True)
class HandAttachment:
    """A prop rigidly attached to an actor wrist during a visibility interval."""
    attachment_id: str
    actor_id: str
    joint: str
    prop: Prop
    offset_x: float = 0.0
    offset_y: float = 0.0
    rotation: float = 0.0
    scale: float = 1.0
    start: float = 0.0
    end: float | None = None

    def validate(self, timeline_duration: float, actors: Sequence[ActorTrack]) -> None:
        if not self.attachment_id.strip() or not self.actor_id.strip():
            raise ValidationError("Attachment and actor IDs cannot be empty")
        if self.joint not in {"wrist_l", "wrist_r"}:
            raise ValidationError("Hand attachment joint must be wrist_l or wrist_r")
        if not all(math.isfinite(v) for v in (
            self.offset_x, self.offset_y, self.rotation, self.scale, self.start
        )):
            raise ValidationError("Attachment transform and timing must be finite")
        if self.scale <= 0 or self.start < 0:
            raise ValidationError("Attachment scale must be positive and start non-negative")
        matching = [actor for actor in actors if actor.actor_id == self.actor_id]
        if len(matching) != 1:
            raise ValidationError(f"Attachment references unknown actor '{self.actor_id}'")
        actor = matching[0]
        end = actor.start + actor.resolved_duration() if self.end is None else self.end
        if not math.isfinite(end) or end < self.start or end > timeline_duration:
            raise ValidationError("Attachment visibility interval is invalid")
        if self.start < actor.start or end > actor.start + actor.resolved_duration():
            raise ValidationError("Attachment interval must fit inside its actor track")
        self.prop.validate(timeline_duration)


@dataclass(frozen=True)
class Timeline:
    width: int
    height: int
    duration: float
    actors: Sequence[ActorTrack]
    props: Sequence[Prop] = field(default_factory=tuple)
    background: str = "#ffffff"
    camera: CameraTrack | None = None
    attachments: Sequence[HandAttachment] = field(default_factory=tuple)

    def validate(self) -> None:
        if self.width <= 0 or self.height <= 0:
            raise ValidationError("Timeline dimensions must be positive")
        if not math.isfinite(self.duration) or self.duration <= 0:
            raise ValidationError("Timeline duration must be positive and finite")
        if not self.actors:
            raise ValidationError("Timeline must contain at least one actor track")
        actor_ids = [track.actor_id for track in self.actors]
        if len(actor_ids) != len(set(actor_ids)):
            raise ValidationError("Actor track IDs must be unique")
        prop_ids = [prop.prop_id for prop in self.props]
        if len(prop_ids) != len(set(prop_ids)):
            raise ValidationError("Prop IDs must be unique")
        for track in self.actors:
            track.validate(self.duration)
        for prop in self.props:
            prop.validate(self.duration)
        attachment_ids = [item.attachment_id for item in self.attachments]
        if len(attachment_ids) != len(set(attachment_ids)):
            raise ValidationError("Attachment IDs must be unique")
        all_prop_ids = prop_ids + [item.prop.prop_id for item in self.attachments]
        if len(all_prop_ids) != len(set(all_prop_ids)):
            raise ValidationError("Static and attached prop IDs must be unique")
        for attachment in self.attachments:
            attachment.validate(self.duration, self.actors)
        if self.camera:
            self.camera.validate(self.duration)


def _render_prop(prop: Prop) -> str:
    common = f'id="{escape(prop.prop_id)}" fill="{escape(prop.fill)}" stroke="{escape(prop.stroke)}"'
    if prop.kind == "rect":
        return f'<rect {common} x="{prop.x:.2f}" y="{prop.y:.2f}" width="{prop.width:.2f}" height="{prop.height:.2f}" />'
    if prop.kind == "circle":
        return f'<circle {common} cx="{prop.x:.2f}" cy="{prop.y:.2f}" r="{prop.width / 2:.2f}" />'
    if prop.kind == "line":
        return f'<line {common} x1="{prop.x:.2f}" y1="{prop.y:.2f}" x2="{prop.x + prop.width:.2f}" y2="{prop.y + prop.height:.2f}" />'
    return f'<text {common} x="{prop.x:.2f}" y="{prop.y:.2f}">{escape(prop.text)}</text>'


def render_timeline_svg(timeline: Timeline, time: float) -> str:
    """Sample all active actor tracks, props and camera into one SVG frame."""
    timeline.validate()
    if not math.isfinite(time):
        raise ValidationError("Frame time must be finite")
    t = min(max(time, 0.0), timeline.duration)
    actors = []
    for track in timeline.actors:
        pose = track.sample(t)
        if pose is not None:
            actors.append(SceneActor(
                track.actor_id, pose, track.x, track.y, track.scale, track.style,
                track.sample_expression(t)
            ))
    if not actors:
        # Keep a valid SVG timeline frame even during a deliberate gap.
        body = f'<rect width="100%" height="100%" fill="{escape(timeline.background)}" />'
    else:
        rendered = render_svg(Scene(timeline.width, timeline.height, timeline.background, actors))
        body = rendered.split(">", 1)[1].rsplit("</svg>", 1)[0]
    for prop in timeline.props:
        end = timeline.duration if prop.end is None else prop.end
        if prop.start <= t <= end:
            body += _render_prop(prop)
    active_by_id = {track.actor_id: track for track in timeline.actors}
    for attachment in timeline.attachments:
        track = active_by_id[attachment.actor_id]
        end = track.start + track.resolved_duration() if attachment.end is None else attachment.end
        if not attachment.start <= t <= end:
            continue
        pose = track.sample(t)
        if pose is None:
            continue
        wrist_x, wrist_y = pose.joints[attachment.joint]
        wrist_x = track.x + wrist_x * track.scale
        wrist_y = track.y + wrist_y * track.scale
        prop = attachment.prop
        placed = Prop(
            prop_id=prop.prop_id, kind=prop.kind,
            x=wrist_x + attachment.offset_x * track.scale,
            y=wrist_y + attachment.offset_y * track.scale,
            width=prop.width * track.scale * attachment.scale,
            height=prop.height * track.scale * attachment.scale,
            fill=prop.fill, stroke=prop.stroke, text=prop.text,
            start=prop.start, end=prop.end,
        )
        body += (
            f'<g id="{escape(attachment.attachment_id)}" '
            f'transform="rotate({attachment.rotation:.2f} {placed.x:.2f} {placed.y:.2f})">'
            f'{_render_prop(placed)}</g>'
        )
    if timeline.camera:
        camera = timeline.camera.sample(t)
        transform = (
            f"translate({timeline.width / 2 + camera.x:.2f} {timeline.height / 2 + camera.y:.2f}) "
            f"scale({camera.zoom:.4f}) translate({-timeline.width / 2:.2f} {-timeline.height / 2:.2f})"
        )
        body = f'<g transform="{transform}">{body}</g>'
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{timeline.width}" '
        f'height="{timeline.height}" viewBox="0 0 {timeline.width} {timeline.height}">'
        f'{body}</svg>'
    )
