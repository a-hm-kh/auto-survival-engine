import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine.production.raster_renderer import render_scene_png


class RasterRendererTests(unittest.TestCase):
    def test_creates_portrait_png(self):
        with tempfile.TemporaryDirectory() as temp:
            path=render_scene_png(
                {"visual_type":"map","visual_intent":"Ocean crossing","on_screen_text":"The voyage"},
                Path(temp)/"scene.png",width=360,height=640,
            )
            self.assertTrue(path.exists())
            with Image.open(path) as image:
                self.assertEqual(image.size,(360,640))
                self.assertEqual(image.format,"PNG")

    def test_story_specific_landmarks_and_objects_change_the_render(self):
        with tempfile.TemporaryDirectory() as temp:
            generic=render_scene_png(
                {"visual_type":"environment","visual_intent":"A historic landmark"},
                Path(temp)/"generic.png",width=360,height=640)
            eiffel=render_scene_png(
                {"visual_type":"environment","visual_intent":"Eiffel Tower","suggested_assets":["eiffel_tower"]},
                Path(temp)/"eiffel.png",width=360,height=640)
            with Image.open(generic) as a, Image.open(eiffel) as b:
                self.assertNotEqual(a.tobytes(),b.tobytes())
            plain=render_scene_png(
                {"visual_type":"map","visual_intent":"Ocean crossing"},
                Path(temp)/"plain.png",width=360,height=640)
            ship=render_scene_png(
                {"visual_type":"map","visual_intent":"Ocean crossing","suggested_assets":["ship"]},
                Path(temp)/"ship.png",width=360,height=640)
            with Image.open(plain) as a, Image.open(ship) as b:
                self.assertNotEqual(a.tobytes(),b.tobytes())

    def test_supports_landscape_environment(self):
        with tempfile.TemporaryDirectory() as temp:
            path=render_scene_png(
                {"visual_type":"environment","visual_intent":"A historic port"},
                Path(temp)/"scene.png",width=640,height=360,
            )
            with Image.open(path) as image:
                self.assertEqual(image.size,(640,360))


if __name__=="__main__":
    unittest.main()
