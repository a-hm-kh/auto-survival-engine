"""Tests for conservative thumbnail learning and reach CSV imports."""
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

from engine.production import thumbnail_learning as learning


class ThumbnailLearningTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db = Path(self.temp.name) / "thumbnail.sqlite3"
        self.patch = patch.object(learning, "DB_PATH", self.db)
        self.patch.start()

    def tearDown(self):
        self.patch.stop()
        self.temp.cleanup()

    def test_imports_official_reach_csv_and_aggregates_weighted_ctr(self):
        for index in range(1, 4):
            learning.record_applied_thumbnail(f"video{index}", "project", "curiosity", "Test", datetime(2026, 12, 19, tzinfo=timezone.utc))
        csv_text = (
            "video_id,date,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
            "video1,2026-12-20,1000,0.10\n"
            "video2,2026-12-21,2000,0.20\n"
            "video3,2026-12-22,2000,0.15\n"
        )
        result = learning.import_reach_csv(csv_text)
        summary = learning.learning_summary(min_impressions=5000, min_videos=3)
        self.assertEqual(result["imported_rows"], 3)
        self.assertEqual(summary["variants"][0]["impressions"], 5000)
        self.assertAlmostEqual(summary["variants"][0]["weighted_ctr"], 0.16)
        self.assertEqual(summary["variants"][0]["evidence_status"], "minimum_sample_met")
        self.assertFalse(summary["automatic_changes"])

    def test_reimports_same_report_id_without_double_counting(self):
        csv_text = (
            "video_id,date,video_thumbnail_impressions,video_thumbnail_impressions_ctr\\n"
            "video1,2026-12-20,1000,0.10\\n"
        )
        first = learning.import_reach_csv(csv_text, report_id="report-1")
        second = learning.import_reach_csv(csv_text, report_id="report-1")
        self.assertEqual(first["imported_rows"], 1)
        self.assertTrue(second["already_imported"])
        self.assertEqual(second["imported_rows"], 0)

    def test_tracks_thumbnail_variant_changes_over_time(self):
        learning.record_applied_thumbnail(
            "video1", "project", "curiosity", "Test",
            datetime(2026, 12, 19, tzinfo=timezone.utc))
        learning.import_reach_csv(
            "video_id,date,video_thumbnail_impressions,video_thumbnail_impressions_ctr\\n"
            "video1,2026-12-20,1000,0.10\\n")
        learning.record_applied_thumbnail(
            "video1", "project", "contrast", "Test",
            datetime(2026, 12, 21, tzinfo=timezone.utc))
        learning.import_reach_csv(
            "video_id,date,video_thumbnail_impressions,video_thumbnail_impressions_ctr\\n"
            "video1,2026-12-22,2000,0.20\\n")
        summary = learning.learning_summary()
        by_variant = {item["variant"]: item for item in summary["variants"]}
        self.assertEqual(by_variant["curiosity"]["impressions"], 1000)
        self.assertEqual(by_variant["contrast"]["impressions"], 2000)

    def test_rejects_csv_without_required_columns(self):
        with self.assertRaisesRegex(ValueError, "CSV must contain"):
            learning.import_reach_csv("video_id,date,views\nx,2026-12-20,0.20\n")

    def test_ignores_invalid_rows_and_marks_small_samples_insufficient(self):
        learning.record_applied_thumbnail("video1", "project", "minimal", "Test", datetime(2026, 12, 19, tzinfo=timezone.utc))
        result = learning.import_reach_csv(
            "video_id,date,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
            "video1,2026-12-20,100,0.25\n"
            "video2,bad-date,20,20\n"
            "video3,2026-12-22,20,1.20\n"
        )
        summary = learning.learning_summary()
        self.assertEqual(result["imported_rows"], 1)
        self.assertEqual(result["ignored_rows"], 2)
        self.assertEqual(summary["variants"][0]["evidence_status"], "insufficient_sample")
        self.assertEqual(summary["recommendation"], "descriptive_only")


if __name__ == "__main__":
    unittest.main()
