from app import database
from app.competitor_research import _duration_seconds, research_competitors


def test_iso8601_duration_parser():
    assert _duration_seconds("PT1H2M3S") == 3723
    assert _duration_seconds("PT45S") == 45
    assert _duration_seconds("P1DT2H") == 93600
    assert _duration_seconds("invalid") == 0


def test_competitor_research_requires_connected_youtube(monkeypatch):
    monkeypatch.setattr("app.competitor_research.youtube_integration._credentials", lambda: None)
    try:
        research_competitors(["post apocalyptic survival story"])
    except RuntimeError as exc:
        assert "Connect your YouTube account" in str(exc)
    else:
        raise AssertionError("Research must require an authorized YouTube account")


def test_research_run_history_persists_in_sqlite(tmp_path, monkeypatch):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "test.sqlite3")
    database.initialize_database()
    payload = {"summary": {"video_count": 2}, "videos": [{"video_id": "abc"}]}
    run_id = database.save_research_run(["survival story"], payload)
    history = database.fetch_research_runs()
    assert history[0]["id"] == run_id
    assert history[0]["queries"] == ["survival story"]
    assert history[0]["result"] == payload


def test_competitor_research_enriches_and_saves_public_video_metrics(tmp_path, monkeypatch):
    from app import competitor_research

    class Request:
        def __init__(self, data):
            self.data = data

        def execute(self):
            return self.data

    class Endpoint:
        def __init__(self, data):
            self.data = data

        def list(self, **kwargs):
            return Request(self.data)

    class FakeYoutube:
        def search(self):
            return Endpoint({"items": [
                {"id": {"videoId": "v1"}, "snippet": {"title": "Storm Shelter", "channelId": "c1", "channelTitle": "Maker", "publishedAt": "2026-12-01T00:00:00Z"}},
                {"id": {"videoId": "v2"}, "snippet": {"title": "Frozen Night", "channelId": "c1", "channelTitle": "Maker", "publishedAt": "2026-12-02T00:00:00Z"}},
            ]})

        def videos(self):
            return Endpoint({"items": [
                {"id": "v1", "snippet": {"title": "Storm Shelter", "channelTitle": "Maker", "publishedAt": "2026-12-01T00:00:00Z"}, "statistics": {"viewCount": "100", "likeCount": "10", "commentCount": "2"}, "contentDetails": {"duration": "PT2M"}},
                {"id": "v2", "snippet": {"title": "Frozen Night", "channelTitle": "Maker", "publishedAt": "2026-12-02T00:00:00Z"}, "statistics": {"viewCount": "200"}, "contentDetails": {"duration": "PT1H"}},
            ]})

        def channels(self):
            return Endpoint({"items": [
                {"id": "c1", "snippet": {"title": "Maker"}, "statistics": {"viewCount": "900", "videoCount": "8", "hiddenSubscriberCount": True}}
            ]})

    monkeypatch.setattr(database, "DB_PATH", tmp_path / "research.sqlite3")
    database.initialize_database()
    monkeypatch.setattr(competitor_research.youtube_integration, "_credentials", lambda: object())
    monkeypatch.setattr(competitor_research, "build", lambda *args, **kwargs: FakeYoutube())

    result = competitor_research.research_competitors(["survival shelter"], max_results=5)
    assert result["summary"]["video_count"] == 2
    assert result["summary"]["median_views"] == 150
    assert result["videos"][0]["video_id"] == "v2"
    assert result["videos"][1]["duration_seconds"] == 120
    assert result["videos"][1]["engagement_rate"] == 12
    assert result["channels"][0]["subscriber_count_hidden"] is True
    assert database.fetch_research_runs()[0]["id"] == result["id"]
