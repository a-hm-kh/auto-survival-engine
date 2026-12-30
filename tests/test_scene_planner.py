import json
import unittest

from engine.production.scene_planner import validate_scene_plan


def blueprint():
    return {
        "title": "Test",
        "format": "short",
        "total_duration_seconds": 10.0,
        "scenes": [
            {"scene_id": "scene-001", "narration": "The ship entered the storm.",
             "duration_seconds": 5.0, "visual_intent": "old", "visual_type": "illustration",
             "suggested_assets": ["ship"], "camera": "wide", "on_screen_text": "",
             "sound_cues": []},
            {"scene_id": "scene-002", "narration": "The crew fought to survive.",
             "duration_seconds": 5.0, "visual_intent": "old", "visual_type": "stickman",
             "suggested_assets": ["crew"], "camera": "medium", "on_screen_text": "",
             "sound_cues": []},
        ],
    }


def plan():
    return {"scenes": [
        {"scene_id": "scene-001", "narration": "The ship entered the storm.",
         "visual_intent": "A wooden ship pitches sharply between towering black waves.",
         "visual_type": "environment", "action": "The bow crashes through a breaking wave.",
         "setting": "Open ocean during a violent night storm.", "characters": ["sailors"],
         "props": ["wooden sailing ship", "waves"], "composition": "Low camera near the bow.",
         "camera": "tracking", "motion": "The camera tracks forward as the ship rises and falls.",
         "on_screen_text": "THE STORM", "sound_cues": ["soft_whoosh"], "duration_seconds": 5.0},
        {"scene_id": "scene-002", "narration": "The crew fought to survive.",
         "visual_intent": "Three sailors pull a rope as spray sweeps across the deck.",
         "visual_type": "stickman", "action": "The crew hauls a taut rope together.",
         "setting": "Slippery deck of the same ship.", "characters": ["three sailors"],
         "props": ["thick rope", "mast"], "composition": "Tight diagonal view across the deck.",
         "camera": "close_up", "motion": "The rope jerks and the sailors lean back in unison.",
         "on_screen_text": "", "sound_cues": ["cinematic_impact"], "duration_seconds": 5.0},
    ]}


class ScenePlannerTests(unittest.TestCase):
    def test_accepts_specific_plan_and_preserves_original_narration(self):
        result = validate_scene_plan(blueprint(), json.dumps(plan()))
        self.assertEqual([x["narration"] for x in result["scenes"]],
                         [x["narration"] for x in blueprint()["scenes"]])
        self.assertEqual(result["scenes"][0]["action"], plan()["scenes"][0]["action"])

    def test_rejects_rewritten_narration(self):
        data = plan()
        data["scenes"][0]["narration"] = "A vessel sailed into a storm."
        with self.assertRaisesRegex(ValueError, "changed its narration"):
            validate_scene_plan(blueprint(), json.dumps(data))

    def test_rejects_generic_or_missing_motion(self):
        data = plan()
        data["scenes"][1]["motion"] = "Moves around."
        with self.assertRaisesRegex(ValueError, "concrete action"):
            validate_scene_plan(blueprint(), json.dumps(data))

    def test_rejects_wrong_scene_ids(self):
        data = plan()
        data["scenes"][0]["scene_id"] = "wrong"
        with self.assertRaisesRegex(ValueError, "ID does not match"):
            validate_scene_plan(blueprint(), json.dumps(data))

    def test_rejects_short_over_sixty_seconds(self):
        source = blueprint()
        source["total_duration_seconds"] = 70
        source["scenes"][0]["duration_seconds"] = 35
        source["scenes"][1]["duration_seconds"] = 35
        data = plan()
        data["scenes"][0]["duration_seconds"] = 35
        data["scenes"][1]["duration_seconds"] = 35
        with self.assertRaisesRegex(ValueError, "exceeds 60 seconds"):
            validate_scene_plan(source, json.dumps(data))


if __name__ == "__main__":
    unittest.main()
