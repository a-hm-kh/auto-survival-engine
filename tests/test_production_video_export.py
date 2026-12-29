import unittest

from engine.production.video_export import build_audio_filter


class VideoExportTests(unittest.TestCase):
    def test_voice_only_audio_graph(self):
        graph, label = build_audio_filter(has_music=False, has_effects=False, duration=12)
        self.assertIn("apad", graph)
        self.assertIn("alimiter", graph)
        self.assertEqual(label, "[aout]")

    def test_music_is_ducked_by_voice(self):
        graph, _ = build_audio_filter(has_music=True, has_effects=False, duration=12)
        self.assertIn("sidechaincompress", graph)
        self.assertIn("ducked_music", graph)

    def test_effects_are_ducked_too(self):
        graph, _ = build_audio_filter(has_music=True, has_effects=True, duration=12)
        self.assertIn("ducked_effects", graph)
        self.assertIn("amix=inputs=3", graph)


if __name__ == "__main__":
    unittest.main()
