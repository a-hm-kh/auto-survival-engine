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


if __name__ == "__main__":
    unittest.main()
