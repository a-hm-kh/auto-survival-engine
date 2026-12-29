"""Tests for conservative thumbnail strategy planning."""
import unittest

from engine.production.thumbnail_strategy import build_thumbnail_strategy


class ThumbnailStrategyTests(unittest.TestCase):
    def test_refuses_to_name_winner_with_insufficient_owned_evidence(self):
        result = build_thumbnail_strategy({
            "variants": [{"variant": "curiosity", "weighted_ctr": 0.08,
                          "evidence_status": "minimum_sample_met"}]
        })
        self.assertEqual(result["evidence_status"], "insufficient_owned_channel_evidence")
        self.assertFalse(result["experiment_protocol"]["automatic_thumbnail_changes"])

    def test_reports_descriptive_observation_when_two_variants_meet_minimums(self):
        result = build_thumbnail_strategy({
            "variants": [
                {"variant": "curiosity", "weighted_ctr": 0.08,
                 "evidence_status": "minimum_sample_met"},
                {"variant": "contrast", "weighted_ctr": 0.10,
                 "evidence_status": "minimum_sample_met"},
            ]
        })
        self.assertEqual(result["evidence_status"], "owned_channel_minimums_met")
        self.assertEqual(result["owned_channel_observation"]["highest_observed_variant"], "contrast")
        self.assertIn("Descriptive association", result["owned_channel_observation"]["interpretation"])

    def test_competitor_pixels_are_summarized_without_ctr_claims(self):
        result = build_thumbnail_strategy({}, [{
            "visual": {"status": "analyzed", "mean_luminance": 0.4,
                       "contrast_index": 0.5, "dominant_colors": ["#112233", "#112233"]}
        }])
        self.assertEqual(result["competitor_visual_reference"]["analyzed_thumbnails"], 1)
        self.assertEqual(result["competitor_visual_reference"]["frequent_colors"][0]["occurrences"], 2)
        self.assertIn("not evidence of CTR", result["competitor_visual_reference"]["interpretation"])


if __name__ == "__main__":
    unittest.main()
