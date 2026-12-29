"""Deterministic minimal Stickman scene primitives."""

from .core import (
    CharacterStyle, ExpressionClip, FaceExpression, MotionClip, Pose, Scene, SceneActor, ValidationError,
    interpolate_pose, render_svg, validate_scene,
)
from .presets import motion_library, point_right_pose, standing_pose, walk_pose, wave_pose
from .timeline import (
    ActorTrack, CameraKeyframe, CameraTrack, HandAttachment, Prop, Timeline, render_timeline_svg,
)
from .assets import ASSETS, AssetTemplate, ShapeSpec, instantiate_asset, list_assets
from .exporter import export_svg_frames

__all__ = [
    "CharacterStyle", "ExpressionClip", "FaceExpression", "MotionClip", "Pose", "Scene", "SceneActor",
    "ValidationError", "interpolate_pose", "render_svg", "validate_scene",
    "motion_library", "point_right_pose", "standing_pose", "walk_pose", "wave_pose",
    "ActorTrack", "CameraKeyframe", "CameraTrack", "HandAttachment", "Prop", "Timeline",
    "render_timeline_svg", "ASSETS", "AssetTemplate", "ShapeSpec",
    "instantiate_asset", "list_assets", "export_svg_frames",
]
