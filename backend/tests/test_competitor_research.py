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
