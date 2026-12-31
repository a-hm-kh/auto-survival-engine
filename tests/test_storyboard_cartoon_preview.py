import tempfile
import unittest
from pathlib import Path
from PIL import Image

from engine.production.scene_renderer import render_storyboard


class StoryboardCartoonPreviewTests(unittest.TestCase):
    def test_character_storyboard_preview_is_cartoon_png(self):
        blueprint = {
            "scenes": [{
                "scene_id": "scene-001",
                "visual_type": "illustration",
                "visual_intent": "Two people talk in a small room.",
                "setting": "A warm living room.",
                "action": "One person explains an idea.",
                "characters": ["Person A", "Person B"],
                "on_screen_text": "THE IDEA",
            }]
        }
        with tempfile.TemporaryDirectory() as temp:
            paths = render_storyboard(blueprint, temp, width=360, height=640)
            self.assertEqual(paths[0].suffix, ".png")
            with Image.open(paths[0]) as image:
                self.assertEqual(image.size, (360, 640))


    def test_environment_storyboard_uses_cartoon_png(self):
        blueprint = {
            "scenes": [{
                "scene_id": "scene-003",
                "visual_type": "environment",
                "visual_intent": "A character walks through a modern city street.",
                "setting": "A city street with tall buildings.",
                "action": "The character walks forward.",
                "characters": ["Traveler"],
            }]
        }
        with tempfile.TemporaryDirectory() as temp:
            paths = render_storyboard(blueprint, temp, width=360, height=640)
            self.assertEqual(paths[0].suffix, ".png")
            with Image.open(paths[0]) as image:
                self.assertEqual(image.size, (360, 640))

    def test_diagram_storyboard_remains_svg(self):
        blueprint = {
            "scenes": [{
                "scene_id": "scene-002",
                "visual_type": "diagram",
                "visual_intent": "A simple process diagram.",
            }]
        }
        with tempfile.TemporaryDirectory() as temp:
            paths = render_storyboard(blueprint, temp, width=360, height=640)
            self.assertEqual(paths[0].suffix, ".svg")
            self.assertIn("<svg", paths[0].read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main()
