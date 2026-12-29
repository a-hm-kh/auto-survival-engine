import tempfile
import unittest
from pathlib import Path

from PIL import Image

from engine.production.thumbnail_engine import render_thumbnail_variants


class ThumbnailEngineTests(unittest.TestCase):
    def test_creates_three_youtube_ready_landscape_variants(self):
        blueprint = {
            "title": "The Bridge That Changed New York",
            "scenes": [{
                "visual_type": "environment",
                "visual_intent": "A historic suspension bridge over a river",
                "on_screen_text": "A bridge changed the city",
                "suggested_assets": ["bridge", "historic_structure"],
            }],
        }
        with tempfile.TemporaryDirectory() as temp:
            paths = render_thumbnail_variants(blueprint, temp)
            self.assertEqual(len(paths), 3)
            self.assertEqual(len({p.name for p in paths}), 3)
            for path in paths:
                with Image.open(path) as image:
                    self.assertEqual(image.size, (1280, 720))
                    self.assertEqual(image.format, "PNG")

    def test_rejects_missing_title_or_scenes(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                render_thumbnail_variants({"title": "", "scenes": []}, temp)


if __name__ == "__main__":
    unittest.main()
