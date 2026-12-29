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

    @patch("backend.app.research._youtube_get")
    def test_topic_demand_uses_recent_sample_and_computes_median(self, youtube):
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

    @patch("backend.app.research.gemini_text", return_value="SCRIPT\nA clear opening.\nSOURCE NOTES")
    def test_script_prompt_requires_evidence_markers(self, gemini):
        result = research.write_script("A topic", {"sources": [{"url": "https://example.org"}]})
        self.assertIn("SOURCE NOTES", result)
        prompt = gemini.call_args.args[0]
        self.assertIn("[Source: URL]", prompt)
        self.assertIn("FACTS TO REVIEW", prompt)


if __name__ == "__main__":
    unittest.main()
