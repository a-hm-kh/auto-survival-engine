"""Deterministic minimal Stickman scene primitives."""

from .core import (
    CharacterStyle, MotionClip, Pose, Scene, SceneActor, ValidationError,
    interpolate_pose, render_svg, validate_scene,
)
from .presets import motion_library, point_right_pose, standing_pose, walk_pose, wave_pose

__all__ = [
    "CharacterStyle", "MotionClip", "Pose", "Scene", "SceneActor",
    "ValidationError", "interpolate_pose", "render_svg", "validate_scene",
    "motion_library", "point_right_pose", "standing_pose", "walk_pose", "wave_pose",
]
