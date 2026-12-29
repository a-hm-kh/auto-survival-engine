from app import database


def test_trend_scan_history_is_persisted_and_limited(monkeypatch, tmp_path):
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "engine.sqlite3")
    database.initialize_database()

    first = {"source": "Wikimedia", "period_start": "2024-01-01"}
    second = {"source": "Wikimedia", "period_start": "2024-02-01"}
    first_id = database.save_trend_scan(first)
    second_id = database.save_trend_scan(second)

    rows = database.fetch_trend_scans(limit=10)
    assert {row["id"] for row in rows} == {first_id, second_id}
    assert rows[0]["result"] == second
    assert rows[1]["result"] == first
    assert rows[0]["created_at"]
