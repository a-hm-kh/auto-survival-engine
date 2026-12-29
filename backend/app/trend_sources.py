from __future__ import annotations

import json
from datetime import date, datetime, timezone
from urllib.error import HTTPError, URLError
from urllib.parse import quote
from urllib.request import Request, urlopen
from typing import Any

# Wikipedia article pageviews are an independent attention proxy, not a direct
# measure of YouTube demand, commercial intent, or total market size.
TREND_TOPICS: list[dict[str, str]] = [
    {"id": "ai-tools", "name": "Artificial intelligence", "article": "Artificial_intelligence"},
    {"id": "personal-finance", "name": "Personal finance", "article": "Personal_finance"},
    {"id": "home-diy", "name": "Do it yourself", "article": "Do_it_yourself"},
    {"id": "history", "name": "History", "article": "History"},
    {"id": "science", "name": "Science", "article": "Science"},
    {"id": "automotive", "name": "Automotive", "article": "Automotive_industry"},
    {"id": "pets", "name": "Pets", "article": "Pet"},
    {"id": "outdoor", "name": "Outdoor recreation", "article": "Outdoor_recreation"},
    {"id": "food", "name": "Cooking", "article": "Cooking"},
    {"id": "language", "name": "Language education", "article": "Language_education"},
]


def _month_start(offset: int, today: date) -> date:
    month_index = today.year * 12 + today.month - 1 + offset
    return date(month_index // 12, month_index % 12 + 1, 1)


def _window_change(values: list[int | None], start: int, end: int) -> float | None:
    earlier = values[start:start + 3]
    later = values[end:end + 3]
    if len(earlier) != 3 or len(later) != 3:
        return None
    # A missing month is unknown, not zero. Do not publish a growth figure
    # unless both complete comparison windows contain all three observations.
    if any(value is None for value in earlier + later):
        return None
    old = sum(earlier)
    new = sum(later)
    if old <= 0:
        return None
    return round((new - old) / old * 100, 1)


def _fetch_pageviews(article: str, start: date, end: date, timeout: float = 12.0) -> dict[str, Any]:
    start_key = start.strftime("%Y%m%d")
    end_key = end.strftime("%Y%m%d")
    title = quote(article.replace(" ", "_"), safe="")
    url = (
        "https://wikimedia.org/api/rest_v1/metrics/pageviews/per-article/"
        f"en.wikipedia/all-access/user/{title}/monthly/{start_key}/{end_key}"
    )
    request = Request(url, headers={
        "User-Agent": "AutoSurvivalEngine/0.1 (niche research; contact: local desktop app)",
        "Accept": "application/json",
    })
    with urlopen(request, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    return payload


def collect_independent_trends(months: int = 24, today: date | None = None) -> dict[str, Any]:
    """Collect monthly English Wikipedia pageviews as a cautious attention proxy."""
    if not 12 <= months <= 60:
        raise ValueError("months must be between 12 and 60.")
    current = today or datetime.now(timezone.utc).date()
    # Use only complete calendar months to avoid comparing partial periods.
    end = _month_start(-1, current)
    start = _month_start(-months, current)
    end_day = date(end.year, end.month, 28)
    while True:
        try:
            end_day = date(end.year, end.month, end_day.day + 1)
        except ValueError:
            break
    end_day = date(end.year, end.month, end_day.day)

    month_starts = [_month_start(offset, current) for offset in range(-months, 0)]
    results: list[dict[str, Any]] = []
    for topic in TREND_TOPICS:
        try:
            payload = _fetch_pageviews(topic["article"], start, end_day)
            by_month: dict[str, int] = {}
            for item in payload.get("items", []):
                stamp = str(item.get("timestamp", ""))
                if len(stamp) >= 6:
                    by_month[stamp[:6]] = int(item.get("views", 0))
            keys = [month.strftime("%Y%m") for month in month_starts]
            values: list[int | None] = [by_month.get(key) for key in keys]
            recent_change = _window_change(values, len(values) - 6, len(values) - 3)
            year_change = None
            if len(values) >= 15:
                year_change = _window_change(values, len(values) - 15, len(values) - 3)
            results.append({
                **topic,
                "status": "available" if by_month else "no_data",
                "monthly_pageviews": [{"month": key, "views": value} for key, value in zip(keys, values)],
                "latest_three_months_vs_previous_three_percent": recent_change,
                "latest_three_months_year_over_year_percent": year_change,
                "source": "English Wikipedia monthly article pageviews",
            })
        except (HTTPError, URLError, TimeoutError, ValueError, json.JSONDecodeError) as exc:
            results.append({
                **topic,
                "status": "unavailable",
                "error_type": type(exc).__name__,
                "monthly_pageviews": [],
                "latest_three_months_vs_previous_three_percent": None,
                "latest_three_months_year_over_year_percent": None,
                "source": "English Wikipedia monthly article pageviews",
            })

    return {
        "source": "Wikimedia Pageviews REST API",
        "source_url": "https://doc.wikimedia.org/generated-data-platform/aqs/analytics-api/",
        "metric": "monthly English Wikipedia article pageviews",
        "period_months": months,
        "period_start": start.isoformat(),
        "period_end": end_day.isoformat(),
        "topics": results,
        "methodology": {
            "interpretation": "Independent public-attention proxy only; not YouTube search volume, audience size, purchase intent, or revenue.",
            "comparison": "Three most recent complete months versus the preceding three complete months; year-over-year compares the same three-month window one year earlier.",
            "limitations": [
                "Each broad niche is represented by one English Wikipedia article, which may not represent the full topic.",
                "Wikipedia traffic is affected by news, events, and encyclopedia readership rather than YouTube demand alone.",
                "Missing months remain unknown and suppress growth comparisons when they fall inside a comparison window.",
                "Do not combine this proxy with YouTube scores as if both measured the same quantity.",
            ],
        },
    }
