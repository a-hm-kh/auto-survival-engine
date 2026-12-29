"""Offline tests for OAuth safety, scheduling guards and resumable publishing."""
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

from backend.app import youtube_channel


class YouTubeChannelTests(unittest.TestCase):
    @patch("backend.app.youtube_channel.keyring.get_password")
    def test_oauth_start_requests_upload_and_analytics_scopes_with_state(self, get_password):
        get_password.side_effect = lambda service, name: {
            "client_id": "desktop-client-id.apps.googleusercontent.com",
            "client_secret": "oauth-client-secret",
        }.get(name)
        result = youtube_channel.start_oauth()
        params = parse_qs(urlparse(result["authorization_url"]).query)
        self.assertEqual(params["state"][0], result["state"])
        self.assertEqual(params["access_type"][0], "offline")
        self.assertEqual(params["prompt"][0], "consent")
        self.assertIn("https://www.googleapis.com/auth/youtube.upload", params["scope"][0])
        self.assertIn("https://www.googleapis.com/auth/youtube.force-ssl", params["scope"][0])
        self.assertIn("https://www.googleapis.com/auth/youtube.readonly", params["scope"][0])
        self.assertIn("https://www.googleapis.com/auth/yt-analytics.readonly", params["scope"][0])
        self.assertEqual(params["redirect_uri"][0], youtube_channel.REDIRECT_URI)

    def test_oauth_callback_rejects_unknown_state(self):
        with self.assertRaisesRegex(ValueError, "state"):
            youtube_channel.complete_oauth("authorization-code", "forged-state")

    @patch("backend.app.youtube_channel.keyring.get_password", return_value=None)
    def test_scheduled_upload_requires_explicit_auto_publish_opt_in(self, _key):
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "render.mp4"
            video.write_bytes(b"mp4")
            future = (datetime.now(timezone.utc) + timedelta(hours=2)).isoformat()
            with self.assertRaisesRegex(RuntimeError, "Enable scheduled publishing"):
                youtube_channel.upload_scheduled_video(video, "Title", "", [], future)

    @patch("backend.app.youtube_channel._authorized_request")
    @patch("backend.app.youtube_channel.keyring.get_password", return_value="true")
    def test_upload_uses_private_status_and_publish_at(self, _key, request):
        init = Mock()
        init.headers = {"Location": "https://upload.example/session"}
        uploaded = Mock()
        uploaded.json.return_value = {"id": "abc123XYZ", "status": {"privacyStatus": "private"}}
        request.side_effect = [init, uploaded]
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "render.mp4"
            video.write_bytes(b"video-bytes")
            future = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
            result = youtube_channel.upload_scheduled_video(video, "A title", "A description",
                                                             ["history", "science"], future)
        self.assertEqual(result["video_id"], "abc123XYZ")
        metadata = request.call_args_list[0].kwargs["json"]
        self.assertEqual(metadata["status"]["privacyStatus"], "private")
        self.assertTrue(metadata["status"]["publishAt"].endswith("Z"))
        self.assertEqual(metadata["snippet"]["tags"], ["history", "science"])
        self.assertEqual(request.call_args_list[1].args[1], "https://upload.example/session")

    @patch("backend.app.youtube_channel.keyring.set_password")
    def test_auto_publish_setting_is_explicit_and_persisted(self, set_password):
        result = youtube_channel.set_auto_publish_enabled(True)
        self.assertEqual(result, {"auto_publish_enabled": True})
        set_password.assert_called_once_with(youtube_channel.SERVICE, "auto_publish", "true")


if __name__ == "__main__":
    unittest.main()
