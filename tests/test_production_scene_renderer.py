import unittest

from engine.production.scene_renderer import render_scene_svg


class SceneRendererTests(unittest.TestCase):
    def test_map_scene_contains_route_and_land_shapes(self):
        svg = render_scene_svg({"visual_type":"map","visual_intent":"Ocean crossing","on_screen_text":"The voyage"})
        self.assertIn("stroke-dasharray", svg)
        self.assertIn("The voyage", svg)

    def test_environment_scene_has_layered_background(self):
        svg = render_scene_svg({"visual_type":"environment","visual_intent":"Historic city"})
        self.assertIn("L", svg)
        self.assertIn("<circle", svg)

    def test_diagram_scene_has_mechanism_panels(self):
        svg = render_scene_svg({"visual_type":"diagram","visual_intent":"A dam"})
        self.assertIn("#3b82a0", svg)

    def test_rejects_tiny_canvas(self):
        with self.assertRaises(ValueError):
            render_scene_svg({}, width=100, height=100)


if __name__ == "__main__":
    unittest.main()
