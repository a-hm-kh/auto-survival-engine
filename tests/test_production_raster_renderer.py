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
