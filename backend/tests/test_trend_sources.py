from datetime import date

import pytest

from app import trend_sources


def test_collect_independent_trends_compares_complete_month_windows(monkeypatch):
    def fake_fetch(article, start, end, timeout=12.0):
        items = []
        cursor = date(start.year, start.month, 1)
        while cursor <= end:
            key = cursor.strftime("%Y%m")
            month_index = (cursor.year - 2024) * 12 + cursor.month
            items.append({"timestamp": key + "0100", "views": month_index * 100})
            if cursor.month == 12:
                cursor = date(cursor.year + 1, 1, 1)
            else:
                cursor = date(cursor.year, cursor.month + 1, 1)
        return {"items": items}

    monkeypatch.setattr(trend_sources, "_fetch_pageviews", fake_fetch)
    result = trend_sources.collect_independent_trends(months=24, today=date(2026, 12, 29))

    assert result["period_start"] == "2024-12-01"
    assert result["period_end"] == "2026-11-30"
    assert len(result["topics"]) == 10
    topic = result["topics"][0]
    assert topic["status"] == "available"
    assert len(topic["monthly_pageviews"]) == 24
    assert topic["latest_three_months_vs_previous_three_percent"] is not None
    assert topic["latest_three_months_year_over_year_percent"] is not None
    assert "not YouTube search volume" in result["methodology"]["interpretation"]


def test_missing_months_are_not_misreported_as_zero_growth(monkeypatch):
    def sparse_fetch(article, start, end, timeout=12.0):
        return {"items": [
            {"timestamp": "2026100100", "views": 100},
            {"timestamp": "2026110100", "views": 120},
        ]}

    monkeypatch.setattr(trend_sources, "_fetch_pageviews", sparse_fetch)
    result = trend_sources.collect_independent_trends(months=12, today=date(2026, 12, 29))
    topic = result["topics"][0]
    assert topic["status"] == "available"
    assert topic["monthly_pageviews"][-3]["views"] is None
    assert topic["latest_three_months_vs_previous_three_percent"] is None


def test_collect_independent_trends_keeps_provider_failures_explicit(monkeypatch):
    def fail(*args, **kwargs):
        raise TimeoutError("provider timed out")

    monkeypatch.setattr(trend_sources, "_fetch_pageviews", fail)
    result = trend_sources.collect_independent_trends(months=12, today=date(2026, 12, 29))

    assert all(topic["status"] == "unavailable" for topic in result["topics"])
    assert all(topic["latest_three_months_vs_previous_three_percent"] is None for topic in result["topics"])


@pytest.mark.parametrize("months", [0, 11, 61])
def test_collect_independent_trends_rejects_unsupported_period(months):
    with pytest.raises(ValueError, match="months"):
        trend_sources.collect_independent_trends(months=months)
