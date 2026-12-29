from __future__ import annotations

import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from googleapiclient.discovery import build

from app import youtube_integration
from app.database import save_research_run


STOP_WORDS = {
    "the", "and", "for", "you", "your", "with", "from", "this", "that", "into",
    "when", "what", "how", "day", "days", "survival", "survive", "surviving",
    "are", "was", "were", "will", "have", "has", "his", "her", "its", "their",
    "after", "before", "over", "under", "but", "not", "can", "one", "two",
}


def _duration_seconds(value: str) -> int:
    match = re.fullmatch(r"P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value or "")
    if not match:
        return 0
    days, hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return days * 86400 + hours * 3600 + minutes * 60 + seconds


def research_competitors(queries: list[str], max_results: int = 20) -> dict[str, Any]:
    cleaned = list(dict.fromkeys(" ".join(q.split()) for q in queries if q.strip()))
    if not cleaned:
        raise ValueError("Enter at least one search phrase.")
    if len(cleaned) > 3:
        raise ValueError("Use no more than three search phrases per research run.")
    if not 5 <= max_results <= 25:
        raise ValueError("max_results must be between 5 and 25.")

    credentials = youtube_integration._credentials()
    if credentials is None:
        raise RuntimeError("Connect your YouTube account in Settings before researching competitors.")

    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    discovered: dict[str, dict[str, Any]] = {}
    for query in cleaned:
        response = youtube.search().list(
            part="snippet", q=query, type="video", order="viewCount",
            maxResults=max_results,
        ).execute()
        for item in response.get("items", []):
            video_id = item.get("id", {}).get("videoId")
            if not video_id:
                continue
            snippet = item.get("snippet", {})
            discovered.setdefault(video_id, {
                "video_id": video_id,
                "title": snippet.get("title", ""),
                "channel_id": snippet.get("channelId", ""),
                "channel_title": snippet.get("channelTitle", ""),
                "published_at": snippet.get("publishedAt", ""),
                "thumbnail_url": snippet.get("thumbnails", {}).get("medium", {}).get("url"),
                "matched_queries": [],
            })["matched_queries"].append(query)

    videos: list[dict[str, Any]] = []
    ids = list(discovered)
    for offset in range(0, len(ids), 50):
        batch_ids = ids[offset:offset + 50]
        if not batch_ids:
            continue
        response = youtube.videos().list(
            part="snippet,statistics,contentDetails", id=",".join(batch_ids),
        ).execute()
        for item in response.get("items", []):
            video_id = item["id"]
            base = discovered.get(video_id, {})
            stats = item.get("statistics", {})
            snippet = item.get("snippet", {})
            published = snippet.get("publishedAt", base.get("published_at", ""))
            try:
                published_dt = datetime.fromisoformat(published.replace("Z", "+00:00"))
                age_days = max(1, (datetime.now(timezone.utc) - published_dt).days)
            except (ValueError, TypeError):
                age_days = None
            views = int(stats.get("viewCount", 0))
            likes = int(stats["likeCount"]) if "likeCount" in stats else None
            comments = int(stats["commentCount"]) if "commentCount" in stats else None
            videos.append({
                **base,
                "title": snippet.get("title", base.get("title", "")),
                "channel_title": snippet.get("channelTitle", base.get("channel_title", "")),
                "published_at": published,
                "views": views,
                "likes": likes,
                "comments": comments,
                "duration_seconds": _duration_seconds(item.get("contentDetails", {}).get("duration", "")),
                "views_per_day": round(views / age_days, 1) if age_days else None,
                "engagement_rate": round((likes + comments) / views * 100, 2)
                    if views and likes is not None and comments is not None else None,
                "url": f"https://www.youtube.com/watch?v={video_id}",
            })

    channel_ids = list(dict.fromkeys(v["channel_id"] for v in videos if v.get("channel_id")))
    channels: dict[str, dict[str, Any]] = {}
    for offset in range(0, len(channel_ids), 50):
        response = youtube.channels().list(
            part="snippet,statistics", id=",".join(channel_ids[offset:offset + 50]),
        ).execute()
        for item in response.get("items", []):
            stats = item.get("statistics", {})
            channels[item["id"]] = {
                "channel_id": item["id"],
                "title": item.get("snippet", {}).get("title", ""),
                "subscribers": int(stats["subscriberCount"]) if "subscriberCount" in stats else None,
                "total_views": int(stats.get("viewCount", 0)),
                "video_count": int(stats.get("videoCount", 0)),
                "subscriber_count_hidden": bool(stats.get("hiddenSubscriberCount", False)),
            }

    for video in videos:
        video["channel"] = channels.get(video.get("channel_id", ""), {})
    videos.sort(key=lambda item: item["views"], reverse=True)
    words = Counter(
        token.lower() for video in videos
        for token in re.findall(r"[A-Za-z]{3,}", video["title"])
        if token.lower() not in STOP_WORDS
    )
    view_counts = sorted(v["views"] for v in videos)
    median_views = (
        view_counts[len(view_counts) // 2] if len(view_counts) % 2
        else (view_counts[len(view_counts) // 2 - 1] + view_counts[len(view_counts) // 2]) / 2
    ) if view_counts else 0
    summary = {
        "video_count": len(videos),
        "channel_count": len(channels),
        "median_views": median_views,
        "top_keywords": [{"word": word, "count": count} for word, count in words.most_common(12)],
        "top_videos": videos[:10],
        "note": "Public video/channel metadata only. Competitor private watch time, CTR, retention, revenue, and subscriber gains are not available.",
    }
    result = {
        "queries": cleaned,
        "max_results_per_query": max_results,
        "videos": videos,
        "channels": list(channels.values()),
        "summary": summary,
    }
    run_id = save_research_run(cleaned, result)
    return {"id": run_id, "created_at": datetime.now(timezone.utc).isoformat(), **result}
