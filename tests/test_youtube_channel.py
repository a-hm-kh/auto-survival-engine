"""Offline tests for OAuth safety, scheduling guards and resumable publishing."""
import sqlite3
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlparse

from backend.app import youtube_channel


class YouTubeChannelTests(unittest.TestCase):
    @patch("backend.app.youtube_channel.channel_profile", side_effect=RuntimeError("No YouTube channel was found for this Google account."))
    @patch("backend.app.youtube_channel.keyring.delete_password")
    @patch("backend.app.youtube_channel.keyring.get_password")
    def test_refresh_status_clears_deleted_channel_and_cached_identity(self, get_password, delete_password, profile):
        get_password.side_effect = lambda service, name: {
            "oauth_token": '{"refresh_token":"refresh-token","channel":{"title":"Old channel"}}',
            "client_id": "client-id", "client_secret": "client-secret",
            "auto_publish": "true", "auto_upload_after_render": "true",
        }.get(name)
        status = youtube_channel.oauth_status(refresh=True)
        self.assertFalse(status["connected"])
        self.assertEqual(status["channel"], {})
        self.assertIn("No YouTube channel was found", status["status_message"])
        deleted = {call.args[1] for call in delete_password.call_args_list}
        self.assertIn("oauth_token", deleted)
        self.assertIn("auto_publish", deleted)
        self.assertIn("auto_upload_after_render", deleted)
        self.assertTrue(status["client_configured"])

    @patch("backend.app.youtube_channel.channel_profile", return_value={"channel_id": "UC-new", "title": "New channel"})
    @patch("backend.app.youtube_channel.keyring.set_password")
    @patch("backend.app.youtube_channel.keyring.get_password")
    def test_refresh_status_replaces_cached_channel_identity(self, get_password, set_password, profile):
        get_password.side_effect = lambda service, name: {
            "oauth_token": '{"refresh_token":"refresh-token","channel":{"title":"Old channel"}}',
            "client_id": "client-id", "client_secret": "client-secret",
        }.get(name)
        status = youtube_channel.oauth_status(refresh=True)
        self.assertTrue(status["connected"])
        self.assertEqual(status["channel"]["title"], "New channel")
        set_password.assert_called_once()
        self.assertIn('"New channel"', set_password.call_args.args[2])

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

    @patch("backend.app.youtube_channel._upload_resumable")
    @patch("backend.app.youtube_channel._authorized_request")
    @patch("backend.app.youtube_channel.keyring.get_password", return_value="true")
    def test_upload_uses_private_status_and_publish_at(self, _key, request, upload):
        init = Mock()
        init.headers = {"Location": "https://upload.example/session"}
        request.return_value = init
        upload.return_value = {"id": "abc123XYZ", "status": {"privacyStatus": "private"}}
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "render.mp4"
            video.write_bytes(b"video-bytes")
            future = (datetime.now(timezone.utc) + timedelta(hours=3)).isoformat()
            result = youtube_channel.upload_scheduled_video(video, "A title", "A description",
                                                             ["history", "science"], future)
        self.assertEqual(result["video_id"], "abc123XYZ")
        metadata = request.call_args.kwargs["json"]
        self.assertEqual(metadata["status"]["privacyStatus"], "private")
        self.assertTrue(metadata["status"]["publishAt"].endswith("Z"))
        self.assertEqual(metadata["snippet"]["tags"], ["history", "science"])
        upload.assert_called_once_with("https://upload.example/session", video)

    @patch("backend.app.youtube_channel.keyring.set_password")
    def test_auto_publish_setting_is_explicit_and_persisted(self, set_password):
        result = youtube_channel.set_auto_publish_enabled(True)
        self.assertEqual(result, {"auto_publish_enabled": True})
        set_password.assert_called_once_with(youtube_channel.SERVICE, "auto_publish", "true")



    def test_reporting_api_creates_job_and_imports_available_reach_report(self):
        csv_data = (
            b"video_id,date,video_thumbnail_impressions,video_thumbnail_impressions_ctr\n"
            b"video123,2026-12-27,1200,0.08\n"
        )
        jobs = Mock()
        jobs.json.return_value = {"jobs": []}
        created = Mock()
        created.json.return_value = {"id": "reach-job-1",
                                     "reportTypeId": "channel_reach_basic_a1"}
        reports = Mock()
        reports.json.return_value = {"reports": [{
            "id": "reach-report-1",
            "downloadUrl": "https://download.example/reach.csv",
        }]}
        download = Mock()
        download.content = csv_data
        with patch.object(youtube_channel, "_authorized_request", side_effect=[jobs, created, reports, download]) as request, patch("engine.production.thumbnail_learning.has_imported_report", return_value=False), patch("engine.production.thumbnail_learning.import_reach_csv", return_value={"imported_rows": 1, "ignored_rows": 0, "already_imported": False, "report_id": "reach-report-1"}):
            result = youtube_channel.sync_thumbnail_reach_reports()
        self.assertTrue(result["job_created"])
        self.assertEqual(result["job_id"], "reach-job-1")
        self.assertEqual(result["imported_reports"], 1)
        self.assertEqual(result["imported_rows"], 1)
        self.assertEqual(request.call_count, 4)
        self.assertEqual(request.call_args_list[1].kwargs["json"]["reportTypeId"],
                         "channel_reach_basic_a1")
        self.assertEqual(request.call_args_list[3].args[1],
                         "https://download.example/reach.csv")

    def test_learning_sync_ranks_repeated_public_upload_slots(self):
        from datetime import datetime, timedelta, timezone
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as folder:
            db_path = Path(folder) / "learning.sqlite3"
            now = datetime.now(timezone.utc)
            videos = []
            video_rows = []
            for index, weeks_ago in enumerate((7, 14, 21), start=1):
                published = (now - timedelta(days=weeks_ago)).replace(
                    hour=10, minute=0, second=0, microsecond=0)
                video_id = f"video{index}XYZ"
                videos.append({
                    "video_id": video_id, "title": f"Video {index}",
                    "published_at": published.isoformat().replace("+00:00", "Z"),
                    "views": index * 1000, "likes": 20, "comments": 2,
                    "privacy_status": "public", "url": "https://youtube.com/watch?v=" + video_id,
                })
                video_rows.append([video_id, index * 500, index * 20, 30.0, 42.0])
            reports = [
                {"rows": [[now.date().isoformat(), 100, 50.0, 30.0, 3]]},
                {"rows": video_rows},
            ]
            with patch.object(youtube_channel, "DB_PATH", db_path), \
                 patch.object(youtube_channel, "_analytics", side_effect=reports) as analytics_call, \
                 patch.object(youtube_channel, "list_recent_videos", return_value=videos), \
                 patch.object(youtube_channel, "channel_profile", return_value={"title": "Test channel"}), \
                 patch.object(youtube_channel.keyring, "set_password"):
                result = youtube_channel.sync_channel_learning(90, "UTC")
            self.assertEqual(result["public_video_sample"], 3)
            video_params = analytics_call.call_args_list[1].args[0]
            self.assertIn("averageViewPercentage", video_params["metrics"])
            self.assertEqual(video_params["maxResults"], "200")
            self.assertEqual(video_params["sort"], "-views")
            self.assertEqual(len(result["posting_recommendations"]), 1)
            recommendation = result["posting_recommendations"][0]
            self.assertEqual(recommendation["hour"], 10)
            self.assertEqual(recommendation["sample_size"], 3)
            self.assertTrue(db_path.exists())



    @patch("backend.app.youtube_channel.keyring.get_password")
    def test_suggest_next_publish_time_uses_top_learned_slot(self, get_password):
        get_password.return_value = '[{"weekday":"Monday","hour":14,"sample_size":3,"average_views_per_day":250.0}]'
        result = youtube_channel.suggest_next_publish_time("UTC")
        local = datetime.fromisoformat(result["local_time"])
        self.assertEqual(local.weekday(), 0)
        self.assertEqual(local.hour, 14)
        self.assertEqual(result["based_on"]["sample_size"], 3)
        self.assertEqual(result["timezone"], "UTC")


    def test_auto_upload_after_render_requires_both_opt_ins_and_connected_channel(self):
        from unittest.mock import patch
        with patch.object(youtube_channel.keyring, "get_password", return_value="true"), \
             patch.object(youtube_channel, "oauth_status", return_value={"connected": True}), \
             patch.object(youtube_channel.keyring, "set_password") as set_password:
            result = youtube_channel.set_auto_upload_after_render(True)
        self.assertEqual(result, {"auto_upload_after_render": True})
        set_password.assert_called_once_with(youtube_channel.SERVICE, "auto_upload_after_render", "true")

    @patch("backend.app.youtube_channel.keyring.get_password", return_value="false")
    def test_auto_upload_after_render_is_blocked_without_scheduled_publish_opt_in(self, _key):
        with self.assertRaisesRegex(RuntimeError, "Enable scheduled publishing"):
            youtube_channel.set_auto_upload_after_render(True)


    @patch("backend.app.youtube_channel._access_token", return_value="access-token")
    @patch("backend.app.youtube_channel.httpx.request")
    def test_resumable_upload_advances_using_youtube_acknowledged_range(self, request, _token):
        first = Mock(status_code=308, headers={"Range": "bytes=0-3"})
        final = Mock(status_code=201, headers={})
        final.json.return_value = {"id": "uploadedVideo"}
        request.side_effect = [first, final]
        with tempfile.TemporaryDirectory() as folder:
            video = Path(folder) / "tiny.mp4"
            video.write_bytes(b"abcdefgh")
            with patch.object(youtube_channel, "UPLOAD_CHUNK_SIZE", 4):
                result = youtube_channel._upload_resumable("https://upload.example/session", video)
        self.assertEqual(result["id"], "uploadedVideo")
        self.assertEqual(request.call_count, 2)
        self.assertEqual(request.call_args_list[0].kwargs["headers"]["Content-Range"], "bytes 0-3/8")
        self.assertEqual(request.call_args_list[1].kwargs["headers"]["Content-Range"], "bytes 4-7/8")
        self.assertEqual(request.call_args_list[1].kwargs["content"], b"efgh")


    def test_private_analytics_database_is_migrated_out_of_web_workspace(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            workspace = root / "workspace"
            workspace.mkdir()
            legacy = workspace / "channel_learning.sqlite3"
            legacy_conn = sqlite3.connect(legacy)
            legacy_conn.execute("CREATE TABLE legacy_marker (value TEXT)")
            legacy_conn.commit()
            legacy_conn.close()
            private_db = root / "private_data" / "channel_learning.sqlite3"
            with patch.object(youtube_channel, "WORKSPACE", workspace), \
                 patch.object(youtube_channel, "DB_PATH", private_db):
                conn = youtube_channel._db()
                conn.close()
            self.assertTrue(private_db.exists())
            self.assertFalse(legacy.exists())
            self.assertNotIn(workspace, private_db.parents)

    @patch("backend.app.youtube_channel.channel_profile", return_value={"channel_id": "UC-owned"})
    @patch("backend.app.youtube_channel._authorized_request")
    def test_custom_thumbnail_upload_checks_ownership_and_sends_image(self, request, _profile):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "thumbnail.png"
            Image.new("RGB", (1280, 720), "navy").save(path)
            owned = Mock()
            owned.json.return_value = {"items": [{"id": "abc123XYZ", "snippet": {"channelId": "UC-owned"}}]}
            uploaded = Mock()
            uploaded.json.return_value = {"items": [{"width": 1280, "height": 720}]}
            request.side_effect = [owned, uploaded]
            result = youtube_channel.upload_custom_thumbnail("abc123XYZ", path)
            self.assertTrue(result["thumbnail_set"])
            self.assertEqual(request.call_count, 2)
            self.assertEqual(request.call_args.kwargs["headers"]["Content-Type"], "image/png")

    @patch("backend.app.youtube_channel.channel_profile", return_value={"channel_id": "UC-other"})
    @patch("backend.app.youtube_channel._authorized_request")
    def test_custom_thumbnail_rejects_video_from_another_channel(self, request, _profile):
        from PIL import Image
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "thumbnail.png"
            Image.new("RGB", (1280, 720), "navy").save(path)
            owned = Mock()
            owned.json.return_value = {"items": [{"id": "abc123XYZ", "snippet": {"channelId": "UC-not-mine"}}]}
            request.return_value = owned
            with self.assertRaisesRegex(ValueError, "does not belong"):
                youtube_channel.upload_custom_thumbnail("abc123XYZ", path)
            self.assertEqual(request.call_count, 1)


if __name__ == "__main__":
    unittest.main()
