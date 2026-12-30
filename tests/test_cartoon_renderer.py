import tempfile
import unittest
from pathlib import Path

from PIL import Image, ImageChops

from engine.production.cartoon_renderer import render_cartoon_scene
from engine.production.raster_renderer import render_scene_png


class CartoonRendererTests(unittest.TestCase):
    def test_renders_vertical_cartoon_at_requested_resolution(self):
        scene = {
            "visual_type": "illustration",
            "visual_intent": "Two friends discuss a surprising discovery in a living room.",
            "setting": "A warm living room with a window.",
            "action": "One friend points toward the table and explains the discovery.",
            "characters": ["Alex", "Sam"],
            "props": ["table", "book"],
            "on_screen_text": "A SURPRISING DISCOVERY",
        }
        with tempfile.TemporaryDirectory() as temp:
            path = render_cartoon_scene(scene, Path(temp) / "scene.png",
                                        width=540, height=960)
            with Image.open(path) as image:
                self.assertEqual(image.size, (540, 960))
                self.assertEqual(image.mode, "RGB")
                self.assertGreater(len(image.getcolors(540 * 960) or []), 30)

    def test_character_scene_uses_cartoon_renderer_through_video_pipeline(self):
        scene = {
            "visual_type": "stickman",
            "visual_intent": "A person waves hello outdoors.",
            "setting": "A sunny park.",
            "action": "The person waves to a friend.",
            "characters": ["Person", "Friend"],
        }
        with tempfile.TemporaryDirectory() as temp:
            path = render_scene_png(scene, Path(temp) / "pipeline.png",
                                    width=360, height=640)
            with Image.open(path) as image:
                self.assertEqual(image.size, (360, 640))
                self.assertGreater(len(image.getcolors(360 * 640) or []), 30)

    def test_renderer_is_deterministic_for_same_scene(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A small office.",
            "action": "A colleague explains a plan.",
            "characters": ["Mira", "Noah"],
            "on_screen_text": "THE PLAN",
        }
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(scene, Path(temp) / "first.png",
                                         width=360, height=640)
            second = render_cartoon_scene(scene, Path(temp) / "second.png",
                                          width=360, height=640)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNone(ImageChops.difference(a, b).getbbox())


    def test_camera_and_composition_change_rendered_frame(self):
        base = {
            "visual_type": "illustration",
            "setting": "A quiet park beside a path.",
            "action": "A traveler explains the route.",
            "characters": ["Traveler"],
            "camera": "wide",
            "composition": "character on the left",
        }
        close = {**base, "camera": "close_up", "composition": "character on the right"}
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(base, Path(temp) / "wide.png", width=360, height=640)
            second = render_cartoon_scene(close, Path(temp) / "close.png", width=360, height=640)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())

    def test_explicit_props_change_rendered_frame(self):
        base = {
            "visual_type": "illustration",
            "setting": "A person works in a small office.",
            "action": "A person studies a plan.",
            "characters": ["Mira"],
        }
        with_props = {**base, "props": ["desk", "laptop", "book", "phone"]}
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(base, Path(temp) / "plain.png", width=360, height=640)
            second = render_cartoon_scene(with_props, Path(temp) / "props.png", width=360, height=640)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())


    def test_wave_and_point_actions_have_distinct_character_poses(self):
        base = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "characters": ["Alex"],
            "camera": "medium",
        }
        waving = {**base, "action": "Alex waves hello."}
        pointing = {**base, "action": "Alex points toward a sign."}
        with tempfile.TemporaryDirectory() as temp:
            wave_path = render_cartoon_scene(waving, Path(temp) / "wave.png", width=360, height=640)
            point_path = render_cartoon_scene(pointing, Path(temp) / "point.png", width=360, height=640)
            with Image.open(wave_path) as a, Image.open(point_path) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())


    def test_motion_hint_changes_expression_or_pose(self):
        base = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "action": "A person stands beside a path.",
            "characters": ["Alex"],
        }
        moving = {**base, "motion": "Alex raises a hand and waves to a passing friend."}
        still = {**base, "motion": "Alex remains still and watches the path."}
        with tempfile.TemporaryDirectory() as temp:
            moving_path = render_cartoon_scene(moving, Path(temp) / "moving.png", width=360, height=640)
            still_path = render_cartoon_scene(still, Path(temp) / "still.png", width=360, height=640)
            with Image.open(moving_path) as a, Image.open(still_path) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())


    def test_wave_pose_changes_over_time(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "action": "Alex waves hello.",
            "characters": ["Alex"],
        }
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(scene, Path(temp) / "t0.png",
                                         width=360, height=640, time_seconds=0.0)
            second = render_cartoon_scene(scene, Path(temp) / "t1.png",
                                          width=360, height=640, time_seconds=0.25)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())



    def test_nodding_motion_changes_head_position_over_time(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "action": "Alex agrees.",
            "motion": "Alex nods in agreement.",
            "characters": ["Alex"],
        }
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(scene, Path(temp) / "nod0.png",
                                         width=360, height=640, time_seconds=0.0)
            second = render_cartoon_scene(scene, Path(temp) / "nod1.png",
                                          width=360, height=640, time_seconds=0.25)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())

    def test_breathing_motion_changes_upper_body_over_time(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A quiet room.",
            "action": "Alex waits calmly.",
            "motion": "Alex breathes gently.",
            "characters": ["Alex"],
        }
        with tempfile.TemporaryDirectory() as temp:
            first = render_cartoon_scene(scene, Path(temp) / "breath0.png",
                                         width=360, height=640, time_seconds=0.0)
            second = render_cartoon_scene(scene, Path(temp) / "breath1.png",
                                          width=360, height=640, time_seconds=0.45)
            with Image.open(first) as a, Image.open(second) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())

    def test_character_blinks_at_a_repeatable_time_interval(self):
        scene = {
            "visual_type": "illustration",
            "setting": "A sunny park.",
            "action": "Alex stands and smiles.",
            "characters": ["Alex"],
        }
        with tempfile.TemporaryDirectory() as temp:
            open_path = render_cartoon_scene(
                scene, Path(temp) / "open.png", width=360, height=640, time_seconds=2.0
            )
            blink_path = render_cartoon_scene(
                scene, Path(temp) / "blink.png", width=360, height=640, time_seconds=2.9
            )
            with Image.open(open_path) as a, Image.open(blink_path) as b:
                self.assertIsNotNone(ImageChops.difference(a, b).getbbox())


if __name__ == "__main__":
    unittest.main()
