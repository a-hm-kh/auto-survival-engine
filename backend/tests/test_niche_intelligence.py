from datetime import datetime, timezone

import pytest

from app import database, niche_intelligence


def test_score_evidence_is_transparent_and_bounded():
    now = datetime.now(timezone.utc).isoformat()
    videos = [
        {"channel_id": "a", "views": 12000, "views_per_day": 120, "published_at": now},
        {"channel_id": "b", "views": 8000, "views_per_day": 80, "published_at": now},
        {"channel_id": "c", "views": 6000, "views_per_day": 60, "published_at": now},
        {"channel_id": "d", "views": 4000, "views_per_day": 40, "published_at": now},
        {"channel_id": "e", "views": 2000, "views_per_day": 20, "published_at": now},
    ]
    result = niche_intelligence.score_evidence(videos)
    assert 0 <= result["provisional_score"] <= 100
    assert result["confidence"] == "low"
    assert result["components"]["sample_size"] == 5
    assert result["components"]["recent_upload_share_90d"] == 100
    assert any("not a representative sample" in item for item in result["limitations"])


def test_score_evidence_handles_empty_sample():
    result = niche_intelligence.score_evidence([])
    assert result["provisional_score"] is None
    assert result["confidence"] == "none"


def test_discovery_requires_youtube_connection(monkeypatch):
    monkeypatch.setattr(niche_intelligence.youtube_integration, "_credentials", lambda: None)
    with pytest.raises(RuntimeError, match="Connect your YouTube account"):
        niche_intelligence.discover_niches()


def test_discovery_persists_all_candidate_results(monkeypatch, tmp_path):
    class Endpoint:
        def __init__(self, response):
            self.response = response

        def list(self, **kwargs):
            return self

        def execute(self):
            return self.response

    class FakeYoutube:
        def search(self):
            return Endpoint({"items": [{
                "id": {"videoId": "video-1"},
                "snippet": {
                    "title": "A practical tutorial",
                    "channelId": "channel-1",
                    "channelTitle": "Example channel",
                    "publishedAt": datetime.now(timezone.utc).isoformat(),
                },
            }]})

        def videos(self):
            return Endpoint({"items": [{
                "id": "video-1",
                "snippet": {"title": "A practical tutorial", "publishedAt": datetime.now(timezone.utc).isoformat()},
                "statistics": {"viewCount": "1000"},
            }]})

    monkeypatch.setattr(database, "DB_PATH", tmp_path / "niches.sqlite3")
    database.initialize_database()
    monkeypatch.setattr(niche_intelligence.youtube_integration, "_credentials", lambda: object())
    monkeypatch.setattr(niche_intelligence, "build", lambda *args, **kwargs: FakeYoutube())

    result = niche_intelligence.discover_niches(max_results=5)
    assert result["candidate_count"] == len(niche_intelligence.CANDIDATES)
    assert result["video_count"] == len(niche_intelligence.CANDIDATES)
    saved = database.fetch_niche_scans()
    assert len(saved) == 1
    assert saved[0]["id"] == result["id"]
    assert saved[0]["result"]["market"] == "global"


def test_discovery_rejects_out_of_range_result_count():
    with pytest.raises(ValueError, match="max_results"):
        niche_intelligence.discover_niches(max_results=4)



def test_score_evidence_accepts_naive_publication_timestamps():
    result = niche_intelligence.score_evidence([{
        "channel_id": "channel-1",
        "views": 500,
        "views_per_day": 10,
        "published_at": "2026-12-01T12:00:00",
    }])
    assert result["components"]["recent_upload_share_90d"] == 100
