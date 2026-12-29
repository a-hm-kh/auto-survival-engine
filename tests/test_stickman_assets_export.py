import json
from pathlib import Path
import tempfile
import unittest

from engine.stickman.assets import instantiate_asset, list_assets
from engine.stickman.core import ValidationError
from engine.stickman.exporter import export_svg_frames
from engine.stickman.presets import motion_library
from engine.stickman.timeline import ActorTrack, Timeline


class AssetLibraryTests(unittest.TestCase):
    def test_catalogue_contains_original_common_objects(self):
        names = list_assets()
        for name in ("building", "car", "house", "money", "phone", "tree"):
            self.assertIn(name, names)

    def test_asset_instance_creates_unique_timed_props(self):
        props = instantiate_asset("car", "hero-car", 10, 20, scale=0.5, start=1, end=3)
        self.assertGreater(len(props), 1)
        self.assertEqual(len({p.prop_id for p in props}), len(props))
        self.assertTrue(all(p.start == 1 and p.end == 3 for p in props))
        self.assertAlmostEqual(props[0].x, 16)

    def test_house_roof_supports_negative_line_offset(self):
        props = instantiate_asset("house", "home", 0, 0)
        roof_lines = [prop for prop in props if prop.kind == "line"]
        self.assertTrue(any(prop.height < 0 for prop in roof_lines))
        timeline = Timeline(320, 180, 2, [
            ActorTrack("actor", motion_library()["idle"], duration=2)
        ], props=props)
        timeline.validate()

    def test_rejects_unknown_asset_and_invalid_scale(self):
        with self.assertRaises(ValidationError):
            instantiate_asset("spaceship", "x", 0, 0)
        with self.assertRaises(ValidationError):
            instantiate_asset("car", "x", 0, 0, scale=0)


class SvgExportTests(unittest.TestCase):
    def make_timeline(self):
        return Timeline(
            320, 180, 1.0,
            [ActorTrack("actor", motion_library()["idle"], duration=1.0)],
        )

    def test_exports_numbered_frames_and_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            manifest = export_svg_frames(self.make_timeline(), temp, fps=4)
            self.assertEqual(manifest["frame_count"], 4)
            self.assertTrue((Path(temp) / "frame-000000.svg").exists())
            saved = json.loads((Path(temp) / "frame-manifest.json").read_text())
            self.assertEqual(saved["frames"], manifest["frames"])

    def test_exported_frame_contains_catalogue_assets(self):
        from engine.stickman.assets import instantiate_asset
        base = self.make_timeline()
        timeline = Timeline(
            base.width, base.height, base.duration, base.actors,
            props=instantiate_asset("phone", "prop-phone", 120, 40),
        )
        with tempfile.TemporaryDirectory() as temp:
            export_svg_frames(timeline, temp, fps=1)
            svg = (Path(temp) / "frame-000000.svg").read_text(encoding="utf-8")
            self.assertIn('id="prop-phone-1"', svg)

    def test_refuses_to_overwrite_by_default(self):
        with tempfile.TemporaryDirectory() as temp:
            export_svg_frames(self.make_timeline(), temp, fps=2)
            with self.assertRaises(FileExistsError):
                export_svg_frames(self.make_timeline(), temp, fps=2)

    def test_rejects_bad_export_parameters(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(ValidationError):
                export_svg_frames(self.make_timeline(), temp, fps=0)


if __name__ == "__main__":
    unittest.main()
