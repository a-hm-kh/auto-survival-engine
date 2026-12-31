"""Tests for server-side auto-upload integration after MP4 rendering."""
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from backend.app import main


class ChannelRenderWorkflowTests(unittest.TestCase):
    def _project(self, folder):
        root = Path(folder)
        (root / "blueprint.json").write_text(json.dumps({
            "title": "Test upload title", "format": "short",
            "total_duration_seconds": 60,
            "scenes": [{
                "scene_id": "scene-001", "narration": "A test scene.",
                "duration_seconds": 60, "visual_intent": "A test scene",
                "visual_type": "illustration", "suggested_assets": ["test"],
                "camera": "wide", "on_screen_text": "TEST", "sound_cues": []
            }]
        }), encoding="utf-8")
        (root / "narration.mp3").write_bytes(b"audio")
        return root

    @patch("backend.app.main.youtube_channel.upload_scheduled_video",
           return_value={"video_id": "abc123XYZ", "url": "https://youtube.com/watch?v=abc123XYZ"})
    @patch("backend.app.main.youtube_channel.suggest_next_publish_time",
           return_value={"scheduled_at": "2027-01-01T18:00:00+00:00"})
    @patch("backend.app.main.youtube_channel.oauth_status",
           return_value={"auto_upload_after_render": True, "auto_publish_enabled": True})
    @patch("backend.app.main.assemble_video", return_value={"resolution": "720x1280", "duration_seconds": 60})
    @patch("backend.app.main.generate_effects_track")
    @patch("backend.app.main.probe_media_duration", return_value=60)
    @patch("backend.app.main.fit_scene_durations_to_audio", side_effect=lambda data, duration: data)
    def test_render_workflow_uploads_automatically_when_both_switches_are_enabled(
            self, _fit, _probe, _effects, _assemble, _status, _slot, upload):
        with tempfile.TemporaryDirectory() as folder:
            project = self._project(folder)
            with patch.object(main, "_project_path", return_value=project):
                result = main.render_project(
                    "a" * 32,
                    main.RenderRequest(auto_upload_after_render=True, timezone="Europe/Paris",
                                       publish_description="Description", publish_tags=["history"]),
                )
        self.assertEqual(result["publication"]["video_id"], "abc123XYZ")
        self.assertIsNone(result["auto_upload_error"])
        upload.assert_called_once()
        self.assertEqual(upload.call_args.args[1], "Test upload title")
        self.assertEqual(upload.call_args.args[2], "Description")
        self.assertEqual(upload.call_args.args[3], ["history"])

    @patch("backend.app.main.youtube_channel.oauth_status",
           return_value={"auto_upload_after_render": False, "auto_publish_enabled": False})
    @patch("backend.app.main.assemble_video", return_value={"resolution": "720x1280", "duration_seconds": 60})
    @patch("backend.app.main.generate_effects_track")
    @patch("backend.app.main.probe_media_duration", return_value=60)
    @patch("backend.app.main.fit_scene_durations_to_audio", side_effect=lambda data, duration: data)
    def test_render_remains_available_but_auto_upload_is_blocked_without_opt_in(
            self, _fit, _probe, _effects, _assemble, _status):
        with tempfile.TemporaryDirectory() as folder:
            project = self._project(folder)
            with patch.object(main, "_project_path", return_value=project), \
                 patch("backend.app.main.youtube_channel.upload_scheduled_video") as upload:
                result = main.render_project(
                    "a" * 32, main.RenderRequest(auto_upload_after_render=True))
        self.assertIsNone(result["publication"])
        self.assertIn("Enable both automatic upload", result["auto_upload_error"])
        upload.assert_not_called()



    @patch("backend.app.main.youtube_channel.upload_scheduled_video",
           return_value={"video_id": "coldStart123"})
    @patch("backend.app.main.youtube_channel.suggest_next_publish_time",
           side_effect=RuntimeError("Not enough channel history"))
    @patch("backend.app.main.youtube_channel.oauth_status",
           return_value={"auto_upload_after_render": True, "auto_publish_enabled": True})
    @patch("backend.app.main.assemble_video", return_value={"resolution": "720x1280", "duration_seconds": 60})
    @patch("backend.app.main.generate_effects_track")
    @patch("backend.app.main.probe_media_duration", return_value=60)
    @patch("backend.app.main.fit_scene_durations_to_audio", side_effect=lambda data, duration: data)
    def test_auto_upload_uses_creator_fallback_time_for_a_new_channel(
            self, _fit, _probe, _effects, _assemble, _status, _slot, upload):
        fallback = "2027-01-02T18:00:00+00:00"
        with tempfile.TemporaryDirectory() as folder:
            project = self._project(folder)
            with patch.object(main, "_project_path", return_value=project):
                result = main.render_project(
                    "b" * 32,
                    main.RenderRequest(auto_upload_after_render=True, timezone="Europe/Paris",
                                       fallback_scheduled_at=fallback),
                )
        self.assertEqual(result["publication"]["video_id"], "coldStart123")
        self.assertEqual(upload.call_args.args[4], fallback)

if __name__ == "__main__":
    unittest.main()
