import unittest

from engine.stickman.core import (
    CharacterStyle, ExpressionClip, FaceExpression, MotionClip, Pose, Scene, SceneActor, ValidationError,
    interpolate_pose, render_svg, validate_scene,
)
from engine.stickman.presets import motion_library, standing_pose

POSE_A = Pose({
    "head": (100, 40), "neck": (100, 58),
    "shoulder_l": (90, 62), "elbow_l": (80, 78), "wrist_l": (72, 92),
    "shoulder_r": (110, 62), "elbow_r": (120, 78), "wrist_r": (128, 92),
    "hip": (100, 105), "knee_l": (90, 130), "ankle_l": (86, 155),
    "knee_r": (110, 130), "ankle_r": (114, 155),
})
POSE_B = Pose({name: (x + 10, y + 5) for name, (x, y) in POSE_A.joints.items()})


class StickmanCoreTests(unittest.TestCase):
    def test_interpolation_midpoint(self):
        middle = interpolate_pose(POSE_A, POSE_B, 0.5)
        self.assertEqual(middle.joints["head"], (105.0, 42.5))

    def test_motion_clip_samples_and_clamps(self):
        clip = MotionClip(1.0, [(0.0, POSE_A), (1.0, POSE_B)])
        self.assertEqual(clip.sample(-1).joints["head"], POSE_A.joints["head"])
        self.assertEqual(clip.sample(2).joints["head"], POSE_B.joints["head"])
        self.assertEqual(clip.sample(0.5).joints["head"], (105.0, 42.5))

    def test_render_svg_contains_character_geometry(self):
        scene = Scene(400, 300, actors=[SceneActor("hero", POSE_A)])
        svg = render_svg(scene)
        self.assertIn('<g id="hero"', svg)
        self.assertIn("<circle", svg)
        self.assertEqual(svg.count("<line"), 10)
        self.assertIn("<circle", svg)
        self.assertTrue(svg.endswith("</svg>"))

    def test_expression_rendering_adds_eyes_and_mouth(self):
        scene = Scene(400, 300, actors=[
            SceneActor("hero", POSE_A, expression=FaceExpression("happy"))
        ])
        svg = render_svg(scene)
        self.assertIn("<circle", svg)
        self.assertIn("<path", svg)

    def test_expression_clip_interpolates_gaze_and_mouth(self):
        clip = ExpressionClip(1.0, [
            (0.0, FaceExpression("neutral", gaze_x=0, mouth_open=0)),
            (1.0, FaceExpression("surprised", gaze_x=1, mouth_open=1)),
        ])
        sampled = clip.sample(0.5)
        self.assertAlmostEqual(sampled.gaze_x, 0.5)
        self.assertAlmostEqual(sampled.mouth_open, 0.5)
        self.assertEqual(sampled.emotion, "surprised")

    def test_expression_clip_rejects_unsorted_keyframes(self):
        clip = ExpressionClip(1.0, [
            (0.8, FaceExpression("happy")),
            (0.2, FaceExpression("sad")),
        ])
        with self.assertRaises(ValidationError):
            clip.validate()

    def test_expression_validation_rejects_invalid_values(self):
        with self.assertRaises(ValidationError):
            FaceExpression("unknown").validate()
        with self.assertRaises(ValidationError):
            FaceExpression("happy", mouth_open=2).validate()

    def test_motion_library_contains_reusable_clips(self):
        library = motion_library()
        self.assertEqual(set(library), {"idle", "point_right", "wave", "walk_cycle"})
        for clip in library.values():
            clip.validate()
            self.assertEqual(set(clip.sample(0).joints), set(standing_pose().joints))

    def test_walk_cycle_returns_to_start_pose(self):
        clip = motion_library()["walk_cycle"]
        self.assertEqual(clip.sample(0).joints, clip.sample(clip.duration).joints)

    def test_rejects_missing_joint(self):
        with self.assertRaises(ValidationError):
            Pose({"head": (1, 2)}).validate()

    def test_rejects_non_finite_coordinates(self):
        broken = Pose({**POSE_A.joints, "head": (float("nan"), 2)})
        with self.assertRaises(ValidationError):
            broken.validate()

    def test_rejects_duplicate_actor_ids(self):
        scene = Scene(100, 100, actors=[SceneActor("same", POSE_A), SceneActor("same", POSE_B)])
        with self.assertRaises(ValidationError):
            validate_scene(scene)

    def test_rejects_invalid_style(self):
        scene = Scene(100, 100, actors=[SceneActor("hero", POSE_A, style=CharacterStyle(stroke_width=0))])
        with self.assertRaises(ValidationError):
            validate_scene(scene)


if __name__ == "__main__":
    unittest.main()
