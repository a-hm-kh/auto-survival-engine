from datetime import date

import pytest

from app import analytics_learning


class FakeRequest:
    def __init__(self, response):
        self.response = response

    def execute(self):
        return self.response


def test_insights_require_minimum_sample():
    result = analytics_learning._insights([
        {"title": "One", "views": 10, "average_view_percentage": 20, "average_view_duration_seconds": 10}
    ])
    assert result[0]["kind"] == "sample_size"
    assert result[0]["confidence"] == "low"


def test_insights_compare_against_channel_medians_without_causal_claims():
    videos = [
        {"title": f"Video {i}", "views": views, "average_view_percentage": retention,
         "average_view_duration_seconds": duration}
        for i, (views, retention, duration) in enumerate([
            (100, 30, 20), (200, 40, 30), (300, 50, 40), (900, 80, 90)
        ])
    ]
    insights = analytics_learning._insights(videos)
    assert any(item["kind"] == "retention" for item in insights)
    assert any("correlation" in item["detail"] for item in insights)
    assert all(item["confidence"] in {"low", "medium"} for item in insights)


def test_performance_report_rejects_invalid_period():
    with pytest.raises(ValueError, match="7 and 90"):
        analytics_learning.performance_report(6)


def test_performance_report_requires_connected_channel(monkeypatch):
    monkeypatch.setattr(analytics_learning.youtube_integration, "_credentials", lambda: None)
    with pytest.raises(RuntimeError, match="not connected"):
        analytics_learning.performance_report(28)


def test_performance_report_fetches_video_metrics_and_persists(monkeypatch):
    class FakeReports:
        def query(self, **kwargs):
            assert kwargs["dimensions"] == "video"
            assert "averageViewPercentage" in kwargs["metrics"]
            return FakeRequest({"rows": [
                ["vid1", 100, 50, 30, 60, 4, 2, 1, 3],
                ["vid2", 200, 120, 45, 70, 8, 3, 2, 5],
                ["vid3", 300, 180, 50, 75, 9, 4, 3, 6],
            ]})

    class FakeAnalytics:
        def reports(self):
            return FakeReports()

    class FakeVideos:
        def list(self, **kwargs):
            return FakeRequest({"items": [
                {"id": "vid1", "snippet": {"title": "One", "publishedAt": "2026-01-01T00:00:00Z"}},
                {"id": "vid2", "snippet": {"title": "Two"}},
                {"id": "vid3", "snippet": {"title": "Three"}},
            ]})

    class FakeYoutube:
        def videos(self):
            return FakeVideos()

    calls = []

    def fake_build(service, version, **kwargs):
        return FakeAnalytics() if service == "youtubeAnalytics" else FakeYoutube()

    monkeypatch.setattr(analytics_learning.youtube_integration, "_credentials", lambda: object())
    monkeypatch.setattr(analytics_learning, "build", fake_build)
    monkeypatch.setattr(
        analytics_learning, "save_analytics_snapshot",
        lambda start, end, report: calls.append((start, end, report)) or "snapshot-1",
    )
    monkeypatch.setattr(
        analytics_learning, "fetch_analytics_snapshots",
        lambda limit: [{"id": "snapshot-1"}],
    )
    result = analytics_learning.performance_report(7, today=date(2026, 12, 20))
    assert result["summary"]["video_count"] == 3
    assert result["summary"]["total_views"] == 600
    assert result["videos"][0]["title"] == "Three"
    assert result["videos"][0]["average_view_percentage"] == 75
    assert result["snapshot_id"] == "snapshot-1"
    assert result["history"][0]["id"] == "snapshot-1"
    assert len(calls) == 1


def test_snapshot_history_is_capped_and_serialized(tmp_path, monkeypatch):
    from app import database

    monkeypatch.setattr(database, "DB_PATH", tmp_path / "analytics.sqlite3")
    database.initialize_database()
    for index in range(32):
        database.save_analytics_snapshot("2026-01-01", "2026-01-28", {"index": index})
    history = database.fetch_analytics_snapshots(40)
    assert len(history) == 30


def test_learning_brief_combines_latest_own_channel_and_public_competitor_signals(monkeypatch):
    snapshot = {
        "id": "snapshot-7",
        "start_date": "2026-12-01",
        "end_date": "2026-12-28",
        "report": {
            "videos": [
                {"title": "Our best story", "views": 900, "average_view_percentage": 72, "url": "https://youtube.com/watch?v=own1"},
                {"title": "Another story", "views": 400, "average_view_percentage": 42, "url": "https://youtube.com/watch?v=own2"},
            ]
        },
    }
    research = [{
        "id": "research-2",
        "result": {
            "summary": {"top_keywords": [{"word": "storm", "count": 4}]},
            "videos": [{"title": "Competitor storm shelter", "views": 12000, "url": "https://youtube.com/watch?v=other"}],
        },
    }]
    monkeypatch.setattr(analytics_learning, "fetch_latest_analytics_snapshot", lambda: snapshot)
    monkeypatch.setattr(analytics_learning, "fetch_research_runs", lambda limit: research)
    brief = analytics_learning.build_learning_brief()
    assert brief["analytics_snapshot_id"] == "snapshot-7"
    assert brief["competitor_research_id"] == "research-2"
    assert brief["actions"][0]["source"] == "own_channel_views"
    assert any(item["source"] == "public_competitor_research" for item in brief["actions"])
    assert any("Do not imitate" in item for item in brief["writing_constraints"])
    assert any("not directly comparable" in item for item in brief["limitations"])


def test_learning_brief_requires_an_analytics_snapshot(monkeypatch):
    monkeypatch.setattr(analytics_learning, "fetch_latest_analytics_snapshot", lambda: None)
    with pytest.raises(RuntimeError, match="Run channel analytics first"):
        analytics_learning.build_learning_brief()
