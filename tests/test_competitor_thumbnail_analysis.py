"""Tests for safe competitor thumbnail visual feature extraction."""
import io
import unittest
from unittest.mock import patch

from PIL import Image

from engine.production.competitor_thumbnail_analysis import analyze_public_thumbnail


def png_bytes():
    image = Image.new("RGB", (1280, 720), (30, 90, 160))
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return buffer.getvalue()


class CompetitorThumbnailAnalysisTests(unittest.TestCase):
    @patch("engine.production.competitor_thumbnail_analysis.httpx.get")
    def test_extracts_visual_features_from_youtube_image_host(self, get):
        get.return_value.content = png_bytes()
        get.return_value.raise_for_status.return_value = None
        result = analyze_public_thumbnail("https://i.ytimg.com/vi/example/hqdefault.jpg")
        self.assertEqual(result["status"], "analyzed")
        self.assertEqual(result["width"], 1280)
        self.assertIn("mean_saturation", result)
        self.assertGreaterEqual(len(result["dominant_colors"]), 1)
        self.assertLessEqual(len(result["dominant_colors"]), 5)
        self.assertTrue(all(color.startswith("#") and len(color) == 7 for color in result["dominant_colors"]))
        self.assertIn("top_left", result["quadrant_luminance"])

    @patch("engine.production.competitor_thumbnail_analysis.httpx.get")
    def test_rejects_non_youtube_host_without_request(self, get):
        result = analyze_public_thumbnail("https://example.com/image.jpg")
        self.assertEqual(result["status"], "skipped")
        get.assert_not_called()

    @patch("engine.production.competitor_thumbnail_analysis.httpx.get")
    def test_rejects_oversized_image(self, get):
        get.return_value.content = b"x" * (5 * 1024 * 1024 + 1)
        get.return_value.raise_for_status.return_value = None
        result = analyze_public_thumbnail("https://i.ytimg.com/vi/example/hqdefault.jpg")
        self.assertEqual(result["status"], "skipped")


if __name__ == "__main__":
    unittest.main()
