"""Tests for niche discovery scoring, persistence and bounded deep-dive flow."""
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app import niche_intelligence as niches


class NicheIntelligenceTests(unittest.TestCase):
    def sample(self, query, max_results):
        index = sum(ord(char) for char in query) % 7 + 1
        return [
            {"video_id": f"{index}{n:010d}", "title": f"Sample title {n} about {query}",
             "channel_title": f"Channel {n}", "channel_id": f"UC{n}",
             "published_at": "2026-10-01T00:00:00Z", "views": index * 1000 * n,
             "views_per_day": float(index * 10 * n), "duration_seconds": 120,
             "url": f"https://www.youtube.com/watch?v={index}{n:010d}"}
            for n in range(1, max_results + 1)
        ]

    def test_duration_parser(self):
        self.assertEqual(niches._duration_seconds("PT1H2M3S"), 3723)
        self.assertEqual(niches._duration_seconds("PT45S"), 45)
        self.assertIsNone(niches._duration_seconds(""))

    def test_first_pass_returns_ten_ranked_hypotheses_and_persists(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(niches, "STORE", Path(folder) / "history.json"), \
                 patch.object(niches, "_fetch_sample", side_effect=self.sample) as fetch:
                result = niches.discover(5)
                self.assertEqual(result["candidate_count"], 10)
                self.assertEqual(fetch.call_count, 10)
                self.assertEqual(result["market"], "Global")
                self.assertEqual(result["language"], "English")
                self.assertTrue(all("provisional_score" in x["evidence"] for x in result["candidates"]))
                saved = niches.history(10)
                self.assertEqual(len(saved["items"]), 1)
                self.assertEqual(saved["items"][0]["result"]["id"], result["id"])

    def test_deep_dive_deduplicates_and_persists(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(niches, "STORE", Path(folder) / "history.json"), \
                 patch.object(niches, "_fetch_sample", side_effect=self.sample) as fetch:
                result = niches.deep_dive("history-mysteries", 5)
                self.assertEqual(fetch.call_count, 5)
                self.assertEqual(result["query_count"], 5)
                self.assertGreater(result["unique_video_count"], 0)
                self.assertIn("duration_buckets", result["format_sample_summary"])
                self.assertEqual(niches.history(10)["items"][0]["result"]["scan_type"], "deep-dive")

    def test_rejects_unknown_niche(self):
        with self.assertRaises(ValueError):
            niches.deep_dive("not-a-niche", 5)

    def test_rejects_unbounded_sample_size(self):
        with self.assertRaises(ValueError):
            niches.discover(50)


if __name__ == "__main__":
    unittest.main()
