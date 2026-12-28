from __future__ import annotations

from datetime import date, timedelta
from statistics import median
from typing import Any

from googleapiclient.discovery import build

from app import youtube_integration
from app.database import fetch_analytics_snapshots, fetch_latest_analytics_snapshot, fetch_research_runs, save_analytics_snapshot

METRICS = (
    "views,estimatedMinutesWatched,averageViewDuration,averageViewPercentage,"
    "likes,comments,shares,subscribersGained"
)


def _number(row: list[Any], index: int, default: float = 0) -> float:
    try:
        value = row[index]
        return float(value) if value is not None else default
    except (IndexError, TypeError, ValueError):
        return default


def _insights(videos: list[dict]) -> list[dict]:
    if len(videos) < 3:
        return [{
            "kind": "sample_size",
            "title": "More data is needed",
            "detail": f"Only {len(videos)} videos have reportable views in this period. Treat any ranking as preliminary until at least three videos are available.",
            "confidence": "low",
        }]
    views_median = median(item["views"] for item in videos)
    retention_values = [item["average_view_percentage"] for item in videos if item["average_view_percentage"] > 0]
    retention_median = median(retention_values) if retention_values else None
    duration_values = [item["average_view_duration_seconds"] for item in videos if item["average_view_duration_seconds"] > 0]
    duration_median = median(duration_values) if duration_values else None
    insights: list[dict] = []
    top = sorted(videos, key=lambda item: item["views"], reverse=True)[:3]
    if top:
        insights.append({
            "kind": "top_views",
            "title": "Topics to inspect first",
            "detail": "Start by reviewing the titles, opening hooks, and subjects of: " + "; ".join(item["title"] for item in top),
            "confidence": "medium" if len(videos) >= 8 else "low",
        })
    if retention_median is not None:
        above = [item for item in videos if item["average_view_percentage"] >= retention_median * 1.15]
        if above:
            insights.append({
                "kind": "retention",
                "title": "Videos with stronger average viewed percentage",
                "detail": f"{len(above)} video(s) are at least 15% above your period median ({retention_median:.1f}%). Compare their pacing and opening structure; this is correlation, not proof of cause.",
                "confidence": "medium" if len(videos) >= 8 else "low",
            })
    if duration_median is not None:
        longer = [item for item in videos if item["average_view_duration_seconds"] >= duration_median * 1.2]
        if longer:
            insights.append({
                "kind": "watch_duration",
                "title": "Longer viewing sessions",
                "detail": f"{len(longer)} video(s) exceed your median average view duration by at least 20%. Check whether their runtime and story progression are repeatable.",
                "confidence": "medium" if len(videos) >= 8 else "low",
            })
    if views_median:
        below = [item for item in videos if item["views"] < views_median * 0.5]
        if below:
            insights.append({
                "kind": "review",
                "title": "Videos worth reviewing",
                "detail": f"{len(below)} video(s) are below half the period median views. Review topic fit and packaging before deciding whether to reuse the format.",
                "confidence": "low",
            })
    return insights


def performance_report(days: int = 28, today: date | None = None) -> dict[str, Any]:
    if not 7 <= days <= 90:
        raise ValueError("days must be between 7 and 90")
    credentials = youtube_integration._credentials()
    if credentials is None:
        raise RuntimeError("YouTube channel is not connected.")
    end = (today or date.today()) - timedelta(days=2)
    start = end - timedelta(days=days - 1)
    analytics = build("youtubeAnalytics", "v2", credentials=credentials, cache_discovery=False)
    response = analytics.reports().query(
        ids="channel==MINE",
        startDate=start.isoformat(),
        endDate=end.isoformat(),
        metrics=METRICS,
        dimensions="video",
        sort="-views",
        maxResults=200,
    ).execute()
    rows = response.get("rows", [])
    video_ids = [str(row[0]) for row in rows if row and row[0]]
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    metadata: dict[str, dict] = {}
    for offset in range(0, len(video_ids), 50):
        batch = video_ids[offset:offset + 50]
        if not batch:
            continue
        details = youtube.videos().list(part="snippet,contentDetails", id=",".join(batch)).execute()
        for item in details.get("items", []):
            metadata[item["id"]] = {
                "title": item.get("snippet", {}).get("title", "Untitled video"),
                "published_at": item.get("snippet", {}).get("publishedAt"),
                "url": f"https://www.youtube.com/watch?v={item['id']}",
            }

    videos = []
    for row in rows:
        video_id = str(row[0])
        watched_minutes = _number(row, 2)
        videos.append({
            "video_id": video_id,
            **metadata.get(video_id, {"title": "Video metadata unavailable", "published_at": None, "url": f"https://www.youtube.com/watch?v={video_id}"}),
            "views": int(_number(row, 1)),
            "watch_time_hours": round(watched_minutes / 60, 2),
            "average_view_duration_seconds": round(_number(row, 3), 1),
            "average_view_percentage": round(_number(row, 4), 2),
            "likes": int(_number(row, 5)),
            "comments": int(_number(row, 6)),
            "shares": int(_number(row, 7)),
            "subscribers_gained": int(_number(row, 8)),
        })
    videos.sort(key=lambda item: item["views"], reverse=True)
    view_values = [item["views"] for item in videos]
    retention_values = [v["average_view_percentage"] for v in videos if v["average_view_percentage"] > 0]
    summary = {
        "video_count": len(videos),
        "total_views": sum(view_values),
        "median_views": median(view_values) if view_values else 0,
        "total_watch_time_hours": round(sum(item["watch_time_hours"] for item in videos), 2),
        "subscribers_gained": sum(item["subscribers_gained"] for item in videos),
        "median_average_view_percentage": round(median(retention_values), 2) if retention_values else None,
    }
    report = {
        "start_date": start.isoformat(),
        "end_date": end.isoformat(),
        "days": days,
        "summary": summary,
        "videos": videos,
        "insights": _insights(videos),
        "limitations": [
            "Metrics are the channel owner's YouTube Analytics data, not competitor-private data.",
            "Average view percentage and average view duration are descriptive signals; they do not prove why a video performed.",
            "Videos with zero reportable views may not appear in the API response.",
            "The newest two days are excluded because Analytics reporting can be delayed.",
        ],
    }
    report["snapshot_id"] = save_analytics_snapshot(start.isoformat(), end.isoformat(), report)
    report["history"] = fetch_analytics_snapshots(limit=8)
    return report



def build_learning_brief() -> dict[str, Any]:
    """Build a human-reviewable, deterministic brief from the latest saved data."""
    snapshot = fetch_latest_analytics_snapshot()
    if snapshot is None:
        raise RuntimeError("Run channel analytics first; no saved performance report exists.")

    report = snapshot["report"]
    videos = report.get("videos", [])
    top_views = sorted(videos, key=lambda item: item.get("views", 0), reverse=True)[:3]
    retention = sorted(
        [item for item in videos if item.get("average_view_percentage", 0) > 0],
        key=lambda item: item.get("average_view_percentage", 0),
        reverse=True,
    )[:3]

    research_runs = fetch_research_runs(limit=1)
    competitor = research_runs[0]["result"] if research_runs else {}
    competitor_videos = competitor.get("videos", [])[:5]
    keywords = (competitor.get("summary") or {}).get("top_keywords", [])[:8]

    actions = []
    if top_views:
        actions.append({
            "source": "own_channel_views",
            "recommendation": "Review the subject, title promise, and opening 15 seconds of these channel videos before choosing the next story angle.",
            "examples": [{"title": item.get("title", ""), "views": item.get("views", 0), "url": item.get("url", "")} for item in top_views],
        })
    if retention:
        actions.append({
            "source": "own_channel_retention",
            "recommendation": "Inspect pacing and clarity in the videos with the strongest average viewed percentage; treat these as hypotheses, not causal findings.",
            "examples": [{"title": item.get("title", ""), "average_view_percentage": item.get("average_view_percentage", 0), "url": item.get("url", "")} for item in retention],
        })
    if keywords or competitor_videos:
        actions.append({
            "source": "public_competitor_research",
            "recommendation": "Use public competitor titles and recurring words only to generate differentiated ideas. Do not copy titles, scripts, thumbnails, or assume their view counts predict your channel's results.",
            "keywords": [item.get("word", "") for item in keywords],
            "examples": [{"title": item.get("title", ""), "views": item.get("views", 0), "url": item.get("url", "")} for item in competitor_videos],
        })
    return {
        "analytics_period": {"start_date": snapshot["start_date"], "end_date": snapshot["end_date"]},
        "analytics_snapshot_id": snapshot["id"],
        "competitor_research_id": research_runs[0]["id"] if research_runs else None,
        "sample_size": len(videos),
        "actions": actions,
        "writing_constraints": [
            "Preserve the established Story Bible, protagonist identity, physical inventory, and continuity.",
            "Use the evidence as creative hypotheses, not guaranteed growth tactics.",
            "Do not imitate competitor wording or reproduce their story beats.",
            "Keep the channel's grounded second-person survival identity.",
            "Do not invent performance data or imply causation.",
        ],
        "limitations": [
            "The brief uses the latest saved analytics snapshot and, if available, the latest competitor research run; it does not fetch fresh data itself.",
            "Competitor figures are public metrics and are not directly comparable to the channel's private retention or watch-time metrics.",
            "Small samples produce weak signals; all recommendations require human review.",
        ],
    }
