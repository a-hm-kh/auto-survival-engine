"""Offline tests for research orchestration and API request shaping."""
import unittest
from unittest.mock import patch, Mock

from backend.app import research


class ResearchWorkflowTests(unittest.TestCase):
    @patch("backend.app.research.get_api_key", return_value="tvly-test-secret-key")
    @patch("backend.app.research.httpx.post")
    def test_tavily_uses_bearer_auth_and_returns_source_records(self, post, _key):
        response = Mock()
        response.json.return_value = {"results": [
            {"title": "Primary source", "url": "https://example.org/source",
             "content": "Evidence excerpt", "score": 0.9}
        ]}
        response.raise_for_status.return_value = None
        post.return_value = response
        result = research.web_search("test topic")
        self.assertEqual(result[0]["url"], "https://example.org/source")
        self.assertEqual(post.call_args.kwargs["headers"]["Authorization"], "Bearer tvly-test-secret-key")
        self.assertNotIn("api_key", post.call_args.kwargs["json"])

    @patch("backend.app.research.get_api_key", return_value="gemini-test-secret-key")
    @patch("backend.app.research.httpx.post")
    def test_gemini_uses_api_key_header(self, post, _key):
        response = Mock()
        response.json.return_value = {"steps": [{"type": "model_output", "content": [{"type": "text", "text": "Draft"}]}]}
        response.raise_for_status.return_value = None
        post.return_value = response
        self.assertEqual(research.gemini_text("write"), "Draft")
        self.assertEqual(post.call_args.kwargs["headers"]["x-goog-api-key"], "gemini-test-secret-key")
        self.assertIn("/v1beta/interactions", post.call_args.args[0])
        self.assertEqual(post.call_args.kwargs["json"]["model"], "gemini-3.8-flash")
        self.assertFalse(post.call_args.kwargs["json"]["store"])



    @patch("backend.app.research.get_api_key", return_value="gemini-test-secret-key")
    @patch("backend.app.research._gemini_post_with_retry")
    def test_gemini_falls_back_to_generate_content_after_interactions_failure(self, post, _key):
        fallback = Mock()
        fallback.json.return_value = {"candidates": [{"content": {"parts": [{"text": "Recovered analysis"}]}}]}
        post.side_effect = [RuntimeError("Interactions API HTTP 503"), fallback]
        self.assertEqual(research.gemini_text("analyze channel"), "Recovered analysis")
        self.assertIn("/v1beta/interactions", post.call_args_list[0].args[0])
        self.assertIn(":generateContent", post.call_args_list[1].args[0])
        self.assertEqual(post.call_args_list[1].args[2]["contents"][0]["parts"][0]["text"], "analyze channel")


    @patch("backend.app.research.analyze_public_thumbnail", return_value={"status": "analyzed", "mean_luminance": 0.4})
    @patch("backend.app.research.gemini_text", return_value="Competitor insights")
    @patch("backend.app.research._youtube_get")
    def test_competitor_analysis_enriches_channel_stats_and_insights(self, youtube, _gemini, _visual):
        youtube.side_effect = [
            {"items": [{"id": {"videoId": "v1"}}, {"id": {"videoId": "v2"}}]},
            {"items": [
                {"id": "v1", "snippet": {"title": "A", "channelTitle": "Channel A", "channelId": "c1", "publishedAt": "2026-12-01T00:00:00Z", "thumbnails": {"high": {"url": "https://i.ytimg.com/vi/v1/hqdefault.jpg", "width": 480, "height": 360}}}, "statistics": {"viewCount": "500", "likeCount": "10", "commentCount": "2"}},
                {"id": "v2", "snippet": {"title": "B", "channelTitle": "Channel A", "channelId": "c1", "publishedAt": "2026-12-02T00:00:00Z"}, "statistics": {"viewCount": "300", "likeCount": "8", "commentCount": "1"}}
            ]},
            {"items": [{"id": "c1", "snippet": {"description": "A public channel"}, "statistics": {"subscriberCount": "12000", "viewCount": "900000", "videoCount": "80"}}]}
        ]
        result = research.competitor_analysis("history", 10)
        self.assertEqual(result["sample_size"], 2)
        self.assertEqual(result["channels"][0]["subscribers"], 12000)
        self.assertEqual(result["channels"][0]["sampled_views"], 800)
        self.assertEqual(result["insights"], "Competitor insights")
        self.assertEqual(result["videos"][0]["thumbnail_url"], "https://i.ytimg.com/vi/v1/hqdefault.jpg")
        self.assertEqual(result["thumbnail_visual_sample_size"], 1)
        self.assertEqual(result["videos"][0]["thumbnail_visual"]["status"], "analyzed")
        self.assertEqual(youtube.call_args_list[2].args[0], "channels")

    @patch("backend.app.research.get_api_key", return_value="youtube-test-secret")
    @patch("backend.app.research.httpx.get")
    def test_youtube_key_is_sent_in_header_not_url(self, get, _key):
        response = Mock()
        response.json.return_value = {"items": []}
        response.raise_for_status.return_value = None
        get.return_value = response
        self.assertEqual(research._youtube_get("search", {"part": "snippet"}), {"items": []})
        self.assertEqual(get.call_args.kwargs["headers"]["x-goog-api-key"], "youtube-test-secret")
        self.assertNotIn("key", get.call_args.kwargs["params"])

    @patch("backend.app.research.gemini_text", return_value="10 ideas")
    @patch("backend.app.research._youtube_get")
    def test_topic_demand_uses_recent_sample_and_computes_median(self, youtube, _gemini):
        youtube.side_effect = [
            {"items": [{"id": {"videoId": "a"}}, {"id": {"videoId": "b"}},
                       {"id": {"videoId": "c"}}, {"id": {"videoId": "d"}}]},
            {"items": [
                {"id": "a", "snippet": {"title": "A", "channelTitle": "One", "publishedAt": "2026-12-01T00:00:00Z"}, "statistics": {"viewCount": "100"}},
                {"id": "b", "snippet": {"title": "B", "channelTitle": "Two", "publishedAt": "2026-12-02T00:00:00Z"}, "statistics": {"viewCount": "200"}},
                {"id": "c", "snippet": {"title": "C", "channelTitle": "Three", "publishedAt": "2026-12-03T00:00:00Z"}, "statistics": {"viewCount": "300"}},
                {"id": "d", "snippet": {"title": "D", "channelTitle": "Four", "publishedAt": "2026-12-04T00:00:00Z"}, "statistics": {"viewCount": "400"}}
            ]}
        ]
        result = research.topic_demand("test", 10)
        self.assertEqual(result["median_views"], 250)
        self.assertEqual(result["total_views"], 1000)
        self.assertEqual(result["window_days"], 90)
        self.assertEqual(youtube.call_args_list[0].args[0], "search")


    @patch("backend.app.research.gemini_text", return_value="Ranked topics")
    @patch("backend.app.research.topic_demand")
    def test_automatic_discovery_compares_all_channel_pillars(self, demand, _gemini):
        demand.side_effect = lambda query, max_videos, include_ideas: {
            "query": query, "median_views": 100 if query == "strange history stories" else 50,
            "total_views": 500, "sample_size": 5, "videos": []
        }
        result = research.discover_topic_demand(5)
        self.assertEqual(len(result["pillars"]), 6)
        self.assertEqual(result["ranked_pillars"][0], "strange history stories")
        self.assertEqual(result["topic_opportunities"], "Ranked topics")
        self.assertTrue(all(call.kwargs["include_ideas"] is False for call in demand.call_args_list))

    @patch("backend.app.research.gemini_text", return_value="SCRIPT\nA clear opening.\nSOURCE NOTES")
    def test_script_prompt_requires_evidence_markers(self, gemini):
        result = research.write_script("A topic", {"sources": [{"url": "https://example.org"}]})
        self.assertIn("SOURCE NOTES", result)
        prompt = gemini.call_args.args[0]
        self.assertIn("[Source: URL]", prompt)
        self.assertIn("FACTS TO REVIEW", prompt)



    @patch("backend.app.research.gemini_text", return_value="Channel learning notes")
    @patch("backend.app.youtube_channel.sync_channel_learning")
    def test_owned_channel_analysis_uses_video_performance_and_posting_history(self, sync, gemini):
        sync.return_value = {
            "channel": {"title": "My channel"},
            "period_days": 90,
            "daily": [{"date": "2026-12-01", "views": 100}],
            "posting_recommendations": [{"weekday": "Tuesday", "hour": 18, "sample_size": 3}],
            "public_video_sample": 3,
            "videos": [
                {"privacy_status": "public", "title": "Strong history story",
                 "published_at": "2026-12-01T18:00:00Z", "published_weekday": "Tuesday",
                 "published_hour": 18, "views": 5000, "views_per_day": 100,
                 "average_view_percentage": 60, "average_view_duration": 40,
                 "likes": 100, "comments": 20},
                {"privacy_status": "private", "title": "Private draft",
                 "published_at": "2026-12-02T18:00:00Z", "views": 0}
            ],
            "limitations": "Small sample",
        }
        result = research.analyze_owned_channel(90, "Europe/Paris")
        self.assertEqual(result["analysis"], "Channel learning notes")
        self.assertEqual(result["public_video_sample"], 3)
        prompt = gemini.call_args.args[0]
        self.assertIn("Strong history story", prompt)
        self.assertNotIn("Private draft", prompt)
        self.assertIn("posting_recommendations", prompt)


    @patch("backend.app.research.gemini_text", return_value="Personalized ideas")
    @patch("backend.app.youtube_channel.sync_channel_learning")
    @patch("backend.app.youtube_channel.oauth_status", return_value={"connected": True})
    @patch("backend.app.research.topic_demand")
    def test_topic_discovery_uses_first_party_channel_learning_when_connected(
            self, demand, _status, sync, gemini):
        demand.side_effect = lambda query, max_videos, include_ideas: {
            "query": query, "median_views": 10, "total_views": 50,
            "sample_size": 5, "videos": []
        }
        sync.return_value = {
            "channel": {"title": "My own channel"},
            "posting_recommendations": [{"weekday": "Friday", "hour": 18, "sample_size": 3}],
            "videos": [{"privacy_status": "public", "title": "My breakout bridge video",
                        "views": 5000, "views_per_day": 100, "average_view_percentage": 60}],
        }
        result = research.discover_topic_demand(5)
        self.assertEqual(result["own_channel_learning"]["status"], "connected")
        self.assertIn("My breakout bridge video", gemini.call_args.args[0])
        self.assertEqual(result["topic_opportunities"], "Personalized ideas")

if __name__ == "__main__":
    unittest.main()
