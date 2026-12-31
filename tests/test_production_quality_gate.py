import unittest

from engine.production.quality_gate import validate_production


def sample(format_name="short", duration=42.0):
    return {
        "format": format_name,
        "total_duration_seconds": duration,
        "scenes": [
            {"scene_id": "s1", "narration": "Opening.", "duration_seconds": duration / 2},
            {"scene_id": "s2", "narration": "Ending.", "duration_seconds": duration / 2},
        ],
    }


class ProductionQualityGateTests(unittest.TestCase):
    def test_accepts_vertical_short_under_sixty_seconds(self):
        report = validate_production(sample(), narration_duration=42)
        self.assertTrue(report.passed)
        self.assertEqual(report.errors, ())

    def test_rejects_short_over_sixty_seconds(self):
        report = validate_production(sample(duration=70), narration_duration=70)
        self.assertFalse(report.passed)
        self.assertIn("maximum is 60s", " ".join(report.errors))

    def test_rejects_non_vertical_short(self):
        report = validate_production(sample(), narration_duration=42, width=1920, height=1080)
        self.assertFalse(report.passed)
        self.assertTrue(any("9:16" in error for error in report.errors))

    def test_long_video_is_not_capped_at_sixty_seconds(self):
        report = validate_production(sample("long", 180), narration_duration=180,
                                     width=1920, height=1080)
        self.assertTrue(report.passed)

    def test_rejects_duplicate_scene_ids(self):
        data = sample()
        data["scenes"][1]["scene_id"] = "s1"
        report = validate_production(data, narration_duration=42)
        self.assertFalse(report.passed)
        self.assertTrue(any("duplicate ID" in error for error in report.errors))


if __name__ == "__main__":
    unittest.main()
