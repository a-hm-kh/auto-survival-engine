import tempfile
import unittest
from pathlib import Path

from engine.production.blueprint import build_blueprint, build_from_file


class BlueprintTests(unittest.TestCase):
    def test_preserves_narration_exactly_across_beats(self):
        narration = (
            "In 1492, Columbus left Spain with three ships. "
            "After weeks at sea, the crew sighted land. "
            "The voyage changed European maps forever."
        )
        result = build_blueprint("A voyage", narration, words_per_scene=8)
        self.assertEqual(" ".join(scene.narration for scene in result.scenes), narration)
        self.assertGreaterEqual(len(result.scenes), 2)
        result.validate()

    def test_historical_visual_cues_propose_map_and_ship(self):
        result = build_blueprint(
            "The voyage", "The crew sailed across the ocean toward an island.",
            words_per_scene=20,
        )
        scene = result.scenes[0]
        self.assertEqual(scene.visual_type, "map")
        self.assertIn("historical_map", scene.suggested_assets)
        self.assertIn("ship", scene.suggested_assets)

    def test_identifies_eiffel_tower_and_ship_assets(self):
        tower = build_blueprint("The Eiffel Tower", "The Eiffel Tower became a famous landmark.")
        self.assertIn("eiffel_tower", tower.scenes[0].suggested_assets)
        voyage = build_blueprint("The voyage", "Three ships crossed the ocean.")
        self.assertIn("ship", voyage.scenes[0].suggested_assets)

    def test_engineering_story_proposes_diagram(self):
        result = build_blueprint(
            "A great dam", "Workers built a dam using a complex machine.",
        )
        self.assertEqual(result.scenes[0].visual_type, "diagram")
        self.assertIn("mechanism", result.scenes[0].suggested_assets)

    def test_explicit_visual_note_is_preserved(self):
        result = build_blueprint(
            "The tower", "It became a symbol of the city.",
            visuals=["A stylized 3D Eiffel Tower at sunset"],
        )
        self.assertEqual(result.scenes[0].visual_intent, "A stylized 3D Eiffel Tower at sunset")
        self.assertEqual(result.scenes[0].visual_type, "environment")

    def test_empty_script_rejected(self):
        with self.assertRaises(ValueError):
            build_blueprint("Empty", "  ")

    def test_invalid_format_rejected(self):
        with self.assertRaises(ValueError):
            build_blueprint("Test", "Some narration.", video_format="vertical")

    def test_json_file_round_trip(self):
        with tempfile.TemporaryDirectory() as temp:
            source = Path(temp) / "script.json"
            target = Path(temp) / "out" / "blueprint.json"
            source.write_text(
                '{"title":"Test","narration":"A short story about a ship.","format":"short"}',
                encoding="utf-8",
            )
            result = build_from_file(source, target)
            self.assertTrue(target.exists())
            self.assertEqual(result.title, "Test")


if __name__ == "__main__":
    unittest.main()
