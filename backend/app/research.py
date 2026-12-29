"""Research workflows backed by Tavily, Gemini and YouTube Data API."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from backend.app.integrations import get_api_key

TIMEOUT = 35.0
GEMINI_MODEL = "gemini-3.8-flash"


def web_search(query: str, max_results: int = 8) -> list[dict[str, Any]]:
    key = get_api_key("tavily")
    response = httpx.post(
        "https://api.tavily.com/search",
        headers={"Authorization": f"Bearer {key}"},
        json={"query": query, "search_depth": "advanced",
              "max_results": max_results, "include_answer": False},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    payload = response.json()
    return [{"title": item.get("title", ""), "url": item.get("url", ""),
             "content": item.get("content", ""), "score": item.get("score")}
            for item in payload.get("results", [])]


def gemini_text(prompt: str) -> str:
    key = get_api_key("gemini")
    response = httpx.post(
        "https://generativelanguage.googleapis.com/v1beta/interactions",
        headers={"x-goog-api-key": key},
        json={"model": GEMINI_MODEL, "input": prompt, "store": False},
        timeout=TIMEOUT,
    )
    response.raise_for_status()
    data = response.json()
    chunks = []
    for step in data.get("steps", []):
        if step.get("type") == "model_output":
            chunks.extend(item.get("text", "") for item in step.get("content", [])
                          if item.get("type") == "text")
    if not chunks:
        raise RuntimeError("Gemini returned no text output")
    return "".join(chunks)


def _youtube_get(endpoint: str, params: dict[str, Any]) -> dict[str, Any]:
    key = get_api_key("youtube")
    response = httpx.get(f"https://www.googleapis.com/youtube/v3/{endpoint}",
                          params=params, headers={"x-goog-api-key": key}, timeout=TIMEOUT)
    response.raise_for_status()
    return response.json()


def competitor_analysis(query: str, max_videos: int = 25) -> dict[str, Any]:
    found = _youtube_get("search", {"part": "snippet", "q": query, "type": "video",
                                    "order": "relevance", "maxResults": max_videos})
    ids = [x["id"]["videoId"] for x in found.get("items", []) if x.get("id", {}).get("videoId")]
    if not ids:
        return {"query": query, "videos": [], "channels": [], "sample_size": 0}
    stats = _youtube_get("videos", {"part": "snippet,statistics,contentDetails",
                                    "id": ",".join(ids)})
    videos, channels = [], {}
    for item in stats.get("items", []):
        snip, stat = item.get("snippet", {}), item.get("statistics", {})
        row = {"video_id": item["id"], "title": snip.get("title", ""),
               "channel": snip.get("channelTitle", ""), "channel_id": snip.get("channelId", ""),
               "published_at": snip.get("publishedAt", ""),
               "views": int(stat.get("viewCount", 0)),
               "likes": int(stat.get("likeCount", 0)),
               "comments": int(stat.get("commentCount", 0)),
               "url": f"https://www.youtube.com/watch?v={item['id']}"}
        videos.append(row)
        channel = channels.setdefault(row["channel_id"], {"channel_id": row["channel_id"],
            "channel": row["channel"], "videos_sampled": 0, "sampled_views": 0, "top_video": ""})
        channel["videos_sampled"] += 1
        channel["sampled_views"] += row["views"]
        if not channel["top_video"] or row["views"] > channel.get("top_views", -1):
            channel["top_video"] = row["title"]
            channel["top_views"] = row["views"]
    ranked = sorted(channels.values(), key=lambda c: c["sampled_views"], reverse=True)
    return {"query": query, "sample_size": len(videos), "videos": sorted(videos, key=lambda x: x["views"], reverse=True),
            "channels": ranked}


def topic_demand(query: str, max_videos: int = 25) -> dict[str, Any]:
    published_after = (datetime.now(timezone.utc) - timedelta(days=90)).isoformat().replace("+00:00", "Z")
    found = _youtube_get("search", {"part": "snippet", "q": query, "type": "video",
        "order": "viewCount", "publishedAfter": published_after, "maxResults": max_videos})
    ids = [x["id"]["videoId"] for x in found.get("items", []) if x.get("id", {}).get("videoId")]
    if not ids:
        return {"query": query, "window_days": 90, "sample_size": 0, "videos": [],
                "median_views": 0, "total_views": 0}
    stats = _youtube_get("videos", {"part": "snippet,statistics", "id": ",".join(ids)})
    videos = []
    for item in stats.get("items", []):
        snip, stat = item.get("snippet", {}), item.get("statistics", {})
        videos.append({"title": snip.get("title", ""), "channel": snip.get("channelTitle", ""),
            "published_at": snip.get("publishedAt", ""), "views": int(stat.get("viewCount", 0)),
            "url": f"https://www.youtube.com/watch?v={item['id']}"})
    views = sorted(v["views"] for v in videos)
    median = (views[len(views)//2] if len(views) % 2 else
              (views[len(views)//2 - 1] + views[len(views)//2]) // 2) if views else 0
    return {"query": query, "window_days": 90, "sample_size": len(videos),
            "total_views": sum(views), "median_views": median,
            "videos": sorted(videos, key=lambda x: x["views"], reverse=True)}


def research_topic(topic: str) -> dict[str, Any]:
    sources = web_search(topic, 10)
    prompt = (
        "You are a careful documentary fact-checking researcher. Analyze the topic using ONLY "
        "the supplied source records. Return concise JSON with keys: overview, claims (array of "
        "{claim, status, source_urls, caveat}), disagreements, missing_evidence, and research_questions. "
        "Status must be supported, partially_supported, disputed, or unsupported. Never invent citations. "
        "A source URL may only be copied from the supplied records.\n\n"
        + json.dumps(sources, ensure_ascii=False)
    )
    analysis = gemini_text(prompt)
    return {"topic": topic, "sources": sources, "analysis": analysis,
            "source_count": len(sources), "verification_note":
            "AI-assisted assessment, not a guarantee of truth. Open primary sources and verify important claims."}


def write_script(topic: str, research: dict[str, Any], format: str = "short",
                 target_minutes: int = 1, tone: str = "curious, cinematic, clear") -> str:
    if format not in {"short", "long"}:
        raise ValueError("Format must be short or long")
    duration = "45–60 seconds" if format == "short" else f"approximately {target_minutes} minutes"
    prompt = (
        "Write an original, high-retention English YouTube documentary/storytelling script. "
        f"Topic: {topic}. Format: {format}; target duration: {duration}; tone: {tone}. "
        "Structure: powerful non-misleading hook, clear narrative progression, vivid but concise "
        "visual beats, smooth transitions, satisfying ending and optional CTA. Avoid filler, "
        "fabricated dialogue, invented facts and sensational claims. Only state factual claims "
        "supported by the supplied research; add inline [Source: URL] markers immediately after "
        "supported factual passages. If evidence is weak, qualify the wording or omit the claim. "
        "After the script, add a separate 'SOURCE NOTES' section listing the URLs actually used "
        "and a 'FACTS TO REVIEW' section for unresolved points. Do not claim that a fact is verified "
        "merely because an AI summary says so.\n\nRESEARCH PACKAGE:\n"
        + json.dumps(research, ensure_ascii=False)
    )
    return gemini_text(prompt)
