import tempfile
import unittest
import wave
from pathlib import Path

from engine.production.sound_design import generate_effects_track


class SoundDesignTests(unittest.TestCase):
    def test_generates_timed_effects_from_scene_cues(self):
        blueprint={"scenes":[
            {"duration_seconds":1.0,"sound_cues":["soft_whoosh"]},
            {"duration_seconds":1.5,"sound_cues":["mechanical_impact","cinematic_impact"]},
        ]}
        with tempfile.TemporaryDirectory() as temp:
            path=Path(temp)/"effects.wav"
            result=generate_effects_track(blueprint,path)
            self.assertEqual(result["cue_count"],3)
            self.assertTrue(path.exists())
            with wave.open(str(path),"rb") as audio:
                self.assertEqual(audio.getnchannels(),1)
                self.assertAlmostEqual(audio.getnframes()/audio.getframerate(),2.5,places=2)
                self.assertGreater(len(audio.readframes(audio.getnframes())),1000)

    def test_unknown_cues_do_not_create_false_effects(self):
        with tempfile.TemporaryDirectory() as temp:
            result=generate_effects_track(
                {"scenes":[{"duration_seconds":1.0,"sound_cues":["unknown"]}]},
                Path(temp)/"silent.wav",
            )
            self.assertEqual(result["cue_count"],0)

    def test_rejects_empty_blueprint(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValueError):
                generate_effects_track({"scenes":[]},Path(temp)/"x.wav")


if __name__=="__main__":
    unittest.main()
