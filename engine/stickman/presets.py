"""Original reusable Stickman pose and motion presets."""
from __future__ import annotations

from .core import MotionClip, Pose


def _shift(pose: Pose, changes: dict[str, tuple[float, float]]) -> Pose:
    joints = dict(pose.joints)
    joints.update(changes)
    return Pose(joints)


def standing_pose() -> Pose:
    """Neutral front-facing pose in a 200x250 local character coordinate space."""
    return Pose({
        "head": (100, 34), "neck": (100, 56),
        "shoulder_l": (84, 62), "elbow_l": (70, 83), "wrist_l": (62, 105),
        "shoulder_r": (116, 62), "elbow_r": (130, 83), "wrist_r": (138, 105),
        "hip": (100, 122), "knee_l": (88, 174), "ankle_l": (84, 226),
        "knee_r": (112, 174), "ankle_r": (116, 226),
    })


def point_right_pose() -> Pose:
    return _shift(standing_pose(), {
        "elbow_r": (139, 54), "wrist_r": (171, 45),
        "elbow_l": (70, 83), "wrist_l": (62, 105),
    })


def wave_pose() -> Pose:
    return _shift(standing_pose(), {
        "elbow_r": (135, 37), "wrist_r": (145, 8),
        "elbow_l": (70, 83), "wrist_l": (62, 105),
    })


def walk_pose(lead: str = "left") -> Pose:
    base = standing_pose()
    if lead == "left":
        return _shift(base, {
            "shoulder_l": (84, 62), "elbow_l": (70, 83), "wrist_l": (72, 103),
            "shoulder_r": (116, 62), "elbow_r": (130, 83), "wrist_r": (126, 103),
            "knee_l": (68, 166), "ankle_l": (49, 211),
            "knee_r": (124, 177), "ankle_r": (139, 226),
        })
    if lead == "right":
        return _shift(base, {
            "shoulder_l": (84, 62), "elbow_l": (70, 83), "wrist_l": (58, 103),
            "shoulder_r": (116, 62), "elbow_r": (130, 83), "wrist_r": (128, 103),
            "knee_l": (76, 177), "ankle_l": (61, 226),
            "knee_r": (132, 166), "ankle_r": (151, 211),
        })
    raise ValueError("lead must be 'left' or 'right'")


def motion_library() -> dict[str, MotionClip]:
    """Return fresh reusable clips with seamless idle, wave, and walk endpoints."""
    stand = standing_pose()
    idle_mid = _shift(stand, {"head": (100, 32), "neck": (100, 55), "hip": (100, 123)})
    left, right = walk_pose("left"), walk_pose("right")
    wave = wave_pose()
    return {
        "idle": MotionClip(2.0, [(0.0, stand), (1.0, idle_mid), (2.0, stand)]),
        "point_right": MotionClip(0.9, [(0.0, stand), (0.45, point_right_pose()), (0.9, point_right_pose())]),
        "wave": MotionClip(1.2, [(0.0, stand), (0.3, wave), (0.6, stand), (0.9, wave), (1.2, stand)]),
        "walk_cycle": MotionClip(1.0, [(0.0, left), (0.5, right), (1.0, left)]),
    }
