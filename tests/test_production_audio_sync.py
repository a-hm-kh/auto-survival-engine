import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from engine.production.video_export import (
    _write_srt, assemble_video, fit_scene_durations_to_audio,
)


class AudioTimingTests(unittest.TestCase):
    def setUp(self):
        self.blueprint = {
            "format": "short",
            "total_duration_seconds": 10.0,
            "scenes": [
                {"scene_id":"scene-001","duration_seconds":4.0,"narration":"First line.","visual_type":"map","visual_intent":"A route","on_screen_text":"First"},
                {"scene_id":"scene-002","duration_seconds":6.0,"narration":"Second line.","visual_type":"environment","visual_intent":"A city","on_screen_text":"Second"},
            ],
        }

    def test_scene_durations_follow_actual_voice_length(self):
        result = fit_scene_durations_to_audio(self.blueprint, 12.5)
        self.assertAlmostEqual(sum(s["duration_seconds"] for s in result["scenes"]), 12.5, places=2)
        self.assertAlmostEqual(result["scenes"][0]["duration_seconds"], 5.0, places=2)
        self.assertEqual(self.blueprint["scenes"][0]["duration_seconds"], 4.0)

    def test_rejects_empty_or_invalid_timing(self):
        with self.assertRaises(ValueError):
            fit_scene_durations_to_audio({"scenes":[]}, 5)
        with self.assertRaises(ValueError):
            fit_scene_durations_to_audio(self.blueprint, 0)

    def test_writes_srt_scene_captions(self):
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"captions.srt"
            _write_srt(self.blueprint["scenes"],path)
            data=path.read_text(encoding="utf-8")
            self.assertIn("00:00:00,000 --> 00:00:04,000",data)
            self.assertIn("Second line.",data)


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg/FFprobe not installed")
class Mp4IntegrationTests(unittest.TestCase):
    def test_produces_mp4_with_music_and_generated_effects_mix(self):
        from engine.production.sound_design import generate_effects_track
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            voice=root/"voice.wav"
            music=root/"music.wav"
            for target,frequency in ((voice,440),(music,220)):
                generated=subprocess.run([
                    "ffmpeg","-y","-f","lavfi","-i",f"sine=frequency={frequency}:duration=1.2",
                    "-ar","44100",str(target)
                ],capture_output=True,text=True)
                self.assertEqual(generated.returncode,0,generated.stderr[-1000:])
            blueprint={"format":"short","scenes":[{
                "scene_id":"scene-001","duration_seconds":1.2,
                "narration":"A test story moves forward.","visual_type":"map",
                "visual_intent":"A route across the ocean","on_screen_text":"Audio mix test",
                "sound_cues":["soft_whoosh"]
            }]}
            effects=root/"effects.wav"
            generate_effects_track(blueprint,effects)
            result=assemble_video(blueprint,voice,root/"mixed.mp4",
                                  music_audio=music,effects_audio=effects,fps=24)
            self.assertTrue((root/"mixed.mp4").is_file())
            self.assertGreater((root/"mixed.mp4").stat().st_size,1000)
            self.assertTrue(result["audio_tracks"]["music"])
            self.assertTrue(result["audio_tracks"]["effects"])

    def test_produces_playable_mp4_and_srt(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp)
            audio=root/"voice.wav"
            generated=subprocess.run([
                "ffmpeg","-y","-f","lavfi","-i","sine=frequency=440:duration=1.2",
                "-ar","44100",str(audio)
            ],capture_output=True,text=True)
            self.assertEqual(generated.returncode,0,generated.stderr[-1000:])
            blueprint={
                "format":"short",
                "scenes":[{"scene_id":"scene-001","duration_seconds":1.2,
                    "narration":"A test narration.","visual_type":"map",
                    "visual_intent":"A route across the ocean","on_screen_text":"Test render"}]
            }
            result=assemble_video(blueprint,audio,root/"test.mp4",fps=24)
            self.assertTrue((root/"test.mp4").is_file())
            self.assertGreater((root/"test.mp4").stat().st_size,1000)
            self.assertTrue((root/"test.srt").is_file())
            self.assertEqual(result["resolution"],"1080x1920")


if __name__=="__main__":
    unittest.main()
