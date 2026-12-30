import unittest

from engine.production.video_export import scene_frame_schedule


class SceneFrameScheduleTests(unittest.TestCase):
    def test_schedule_preserves_exact_scene_duration(self):
        schedule = scene_frame_schedule(1.05, 30)
        self.assertAlmostEqual(sum(duration for _, duration in schedule), 1.05, places=8)
        self.assertEqual(len(schedule), 32)
        self.assertAlmostEqual(schedule[-1][1], 1 / 30 - 0.0166666667, places=7)

    def test_schedule_uses_monotonic_frame_timestamps(self):
        schedule = scene_frame_schedule(0.5, 24)
        times = [timestamp for timestamp, _ in schedule]
        self.assertEqual(times, sorted(times))
        self.assertEqual(times[0], 0.0)

    def test_invalid_schedule_is_rejected(self):
        with self.assertRaises(ValueError):
            scene_frame_schedule(0, 30)
        with self.assertRaises(ValueError):
            scene_frame_schedule(1, 0)


if __name__ == "__main__":
    unittest.main()
