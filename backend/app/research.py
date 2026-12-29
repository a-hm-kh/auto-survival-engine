"""Research workflows backed by Tavily, Gemini and YouTube Data API."""
from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Any

import httpx

from backend.app.integrations import get_api_key
from engine.production.competitor_thumbnail_analysis import analyze_public_thumbnail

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


def _gemini_post_with_retry(url: str, key: str, payload: dict[str, Any]) -> httpx.Response:
    """Retry transient Gemini failures briefly; never retry permanent 4xx errors."""
    last_error: Exception | None = None
    for attempt, delay in enumerate((0, 1, 2), start=1):
        if delay:
            import time
            time.sleep(delay)
        try:
            response = httpx.post(
                url, headers={"x-goog-api-key": key}, json=payload,
                timeout=httpx.Timeout(TIMEOUT, connect=10),
            )
            if response.status_code not in (408, 429, 500, 502, 503, 504):
                response.raise_for_status()
                return response
            last_error = RuntimeError(
                f"Gemini HTTP {response.status_code}: {response.text[:500]}"
            )
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code not in (408, 429, 500, 502, 503, 504):
                raise
            last_error = exc
        except (httpx.TimeoutException, httpx.TransportError) as exc:
            last_error = exc
    assert last_error is not None
    raise last_error


def gemini_text(prompt: str) -> str:
    """Use Interactions API, then fall back to the mature generateContent API.

    A 5xx/timeout from the beta Interactions endpoint must not prevent channel
    learning when the same model is reachable through generateContent.
    """
    key = get_api_key("gemini")
    headers_payload = {"model": GEMINI_MODEL, "input": prompt, "store": False}
    interactions_error: Exception | None = None
    try:
        response = _gemini_post_with_retry(
            "https://generativelanguage.googleapis.com/v1beta/interactions",
            key, headers_payload,
        )
        data = response.json()
        chunks = []
        for step in data.get("steps", []):
            if step.get("type") == "model_output":
                chunks.extend(item.get("text", "") for item in step.get("content", [])
                              if item.get("type") == "text")
        if chunks:
            return "".join(chunks)
        interactions_error = RuntimeError("Gemini Interactions API returned no text output")
    except (httpx.HTTPError, RuntimeError) as exc:
        interactions_error = exc

    # Fallback to the standard content-generation endpoint on transient
    # Interactions API failures or an empty beta response.
    try:
        response = _gemini_post_with_retry(
            f"https://generativelanguage.googleapis.com/v1beta/models/{GEMINI_MODEL}:generateContent",
            key,
            {"contents": [{"role": "user", "parts": [{"text": prompt}]}],
             "generationConfig": {"temperature": 0.2}},
        )
        data = response.json()
        chunks = [
            part.get("text", "")
            for candidate in data.get("candidates", [])
            for part in candidate.get("content", {}).get("parts", [])
            if part.get("text")
        ]
        if chunks:
            return "".join(chunks)
        raise RuntimeError("Gemini generateContent returned no text output")
    except (httpx.HTTPError, RuntimeError) as fallback_error:
        raise RuntimeError(
            "Gemini analysis failed on both API endpoints. "
            f"Interactions API: {interactions_error}. "
            f"generateContent fallback: {fallback_error}"
        ) from fallback_error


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
        thumbnail_set = snip.get("thumbnails", {})
        thumbnail = (thumbnail_set.get("maxres") or thumbnail_set.get("standard")
                     or thumbnail_set.get("high") or thumbnail_set.get("medium")
                     or thumbnail_set.get("default") or {})
        row = {"video_id": item["id"], "title": snip.get("title", ""),
               "channel": snip.get("channelTitle", ""), "channel_id": snip.get("channelId", ""),
               "published_at": snip.get("publishedAt", ""),
               "views": int(stat.get("viewCount", 0)),
               "likes": int(stat.get("likeCount", 0)),
               "comments": int(stat.get("commentCount", 0)),
               "thumbnail_url": thumbnail.get("url", ""),
               "thumbnail_width": thumbnail.get("width"),
               "thumbnail_height": thumbnail.get("height"),
               "url": f"https://www.youtube.com/watch?v={item['id']}"}
        videos.append(row)
        channel = channels.setdefault(row["channel_id"], {"channel_id": row["channel_id"],
            "channel": row["channel"], "videos_sampled": 0, "sampled_views": 0, "top_video": ""})
        channel["videos_sampled"] += 1
        channel["sampled_views"] += row["views"]
        if not channel["top_video"] or row["views"] > channel.get("top_views", -1):
            channel["top_video"] = row["title"]
            channel["top_views"] = row["views"]
    channel_ids = [channel_id for channel_id in channels if channel_id]
    if channel_ids:
        details = _youtube_get("channels", {"part": "snippet,statistics", "id": ",".join(channel_ids)})
        for item in details.get("items", []):
            channel = channels.get(item["id"])
            if not channel:
                continue
            stats = item.get("statistics", {})
            channel["subscribers"] = int(stats.get("subscriberCount", 0))
            channel["total_channel_views"] = int(stats.get("viewCount", 0))
            channel["published_video_count"] = int(stats.get("videoCount", 0))
            channel["description"] = item.get("snippet", {}).get("description", "")[:500]
    ranked = sorted(channels.values(), key=lambda c: c["sampled_views"], reverse=True)
    ranked_videos = sorted(videos, key=lambda x: x["views"], reverse=True)
    # Analyze a bounded subset to keep research latency and network usage predictable.
    visual_sample = []
    for video in ranked_videos[:12]:
        visual = analyze_public_thumbnail(video.get("thumbnail_url", "")) if video.get("thumbnail_url") else {
            "status": "unavailable", "reason": "No public thumbnail URL returned by YouTube."}
        video["thumbnail_visual"] = visual
        if visual.get("status") == "analyzed":
            visual_sample.append({"video_id": video["video_id"], "title": video["title"],
                                  "channel": video["channel"], "visual": visual})
    insights = "Connect Google Gemini to generate a narrative competitor breakdown."
    try:
        prompt = (
            "Analyze this public YouTube search sample for a creator planning an original English "
            "educational/storytelling channel. Return: content patterns, recurring hooks, title/angle "
            "patterns, apparent audience interests, gaps and 5 differentiated video opportunities. "
            "Use only the supplied sample; distinguish observed facts from hypotheses; never infer "
            "retention, revenue or audience demographics. Cite video titles as evidence.\\n\\n"
            + json.dumps({"channels": ranked[:15], "videos": ranked_videos[:20]}, ensure_ascii=False)
        )
        insights = gemini_text(prompt)
    except Exception as exc:
        insights = f"AI breakdown unavailable: {exc}"
    return {"query": query, "sample_size": len(videos), "videos": ranked_videos,
            "channels": ranked, "insights": insights,
            "thumbnail_visual_sample_size": len(visual_sample),
            "thumbnail_visual_patterns": visual_sample,
            "limitations": "Search sample only; not full-channel analytics, retention, revenue or demographics. Thumbnail analysis uses pixel-level composition signals only; it does not read text, identify faces, or reveal competitor CTR."}


def topic_demand(query: str, max_videos: int = 25, include_ideas: bool = True) -> dict[str, Any]:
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
    ranked_videos = sorted(videos, key=lambda x: x["views"], reverse=True)
    ideas = "Connect Google Gemini to turn the observed demand sample into topic opportunities."
    if include_ideas:
      try:
        ideas = gemini_text(
            "You are a YouTube niche analyst. Based ONLY on this sample of videos published in the "
            "last 90 days, propose 10 original English video topics for a hybrid educational storytelling "
            "channel. For each, include: topic title, why the sample suggests interest, a distinctive angle, "
            "and the sample video titles supporting the hypothesis. Do not invent search volumes or claim "
            "that the sample proves demand. Separate direct evidence from hypotheses.\n\n"
            + json.dumps({"niche": query, "sample": ranked_videos[:20]}, ensure_ascii=False)
        )
      except Exception as exc:
        ideas = f"Topic suggestions unavailable: {exc}"
    return {"query": query, "window_days": 90, "sample_size": len(videos),
            "total_views": sum(views), "median_views": median,
            "videos": ranked_videos, "topic_opportunities": ideas,
            "limitations": "A ranked YouTube sample, not total search volume or guaranteed future demand."}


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


def discover_topic_demand(max_videos: int = 15, timezone_name: str = "UTC") -> dict[str, Any]:
    """Compare broad channel pillars, then propose topics from their recent performance samples."""
    pillars = [
        "strange history stories",
        "engineering mysteries and mega structures",
        "science explained strange facts",
        "historical what if scenarios",
        "true survival and exploration stories",
        "mysterious places and discoveries",
    ]
    samples = []
    for pillar in pillars:
        try:
            result = topic_demand(pillar, max_videos=max_videos, include_ideas=False)
            samples.append(result)
        except Exception as exc:
            samples.append({"query": pillar, "sample_size": 0, "median_views": 0,
                            "total_views": 0, "videos": [], "error": str(exc)})
    ranked = sorted(samples, key=lambda x: (x.get("median_views", 0), x.get("total_views", 0)),
                    reverse=True)
    evidence = [{"pillar": item["query"], "median_views": item.get("median_views", 0),
                 "total_views": item.get("total_views", 0), "sample_size": item.get("sample_size", 0),
                 "top_videos": item.get("videos", [])[:5]} for item in ranked]
    own_channel_context: dict[str, Any] = {"status": "not connected"}
    try:
        from backend.app import youtube_channel
        if youtube_channel.oauth_status()["connected"]:
            own = youtube_channel.sync_channel_learning(90, timezone_name)
            own_channel_context = {
                "status": "connected",
                "channel": own["channel"],
                "posting_recommendations": own["posting_recommendations"],
                "top_own_videos": sorted(
                    [{"title": v["title"], "views": v.get("views"),
                      "views_per_day": v.get("views_per_day"),
                      "average_view_percentage": v.get("average_view_percentage")}
                     for v in own["videos"] if v.get("privacy_status") == "public"],
                    key=lambda x: x.get("views_per_day") or 0, reverse=True
                )[:15],
            }
    except Exception as exc:
        own_channel_context = {"status": "unavailable", "reason": str(exc)[:240]}
    ideas = "Connect Gemini to generate ranked topic ideas from these six channel pillars."
    try:
        ideas = gemini_text(
            "You are a rigorous YouTube niche researcher for a global English-language hybrid "
            "educational storytelling channel. Compare these six topic-pillar samples, all drawn "
            "from YouTube videos published in the last 90 days. Also use the creator's own channel "
            "history if supplied: identify what appears to work on that channel, but do not overfit "
            "a small sample or assume correlation proves causation. Rank the pillars by external "
            "observed signal and channel fit, then propose 12 specific original video ideas. For every "
            "idea provide: working title, pillar, external evidence, any relevant own-channel evidence, "
            "a distinctive angle, competition risk, and confidence (low/medium/high). Do not invent "
            "search volume, viewer demographics, retention, revenue or causal conclusions. Explain "
            "sample limitations.\n\n"
            + json.dumps({"external_market_sample": evidence,
                          "own_channel_learning": own_channel_context}, ensure_ascii=False)
        )
    except Exception as exc:
        ideas = f"AI topic ranking unavailable: {exc}"
    return {"market": "global English-language YouTube", "window_days": 90,
            "pillars": evidence, "ranked_pillars": [x["query"] for x in ranked],
            "topic_opportunities": ideas, "own_channel_learning": own_channel_context,
            "limitations": "Six predefined topic pillars and public YouTube search samples; own-channel data is optional and directional, not full search volume or guaranteed demand."}


def test_integration(provider: str) -> dict[str, Any]:
    """Make one minimal authenticated request without exposing the credential."""
    if provider == "gemini":
        answer = gemini_text("Reply with exactly: CONNECTION_OK")
        return {"provider": provider, "connected": "CONNECTION_OK" in answer,
                "message": "Gemini Interactions API responded."}
    if provider == "tavily":
        results = web_search("historical engineering facts", max_results=1)
        return {"provider": provider, "connected": True,
                "message": f"Tavily Search responded with {len(results)} result(s)."}
    if provider == "youtube":
        data = _youtube_get("search", {"part": "snippet", "q": "history",
                                       "type": "video", "maxResults": 1})
        return {"provider": provider, "connected": True,
                "message": f"YouTube Data API responded with {len(data.get('items', []))} result(s)."}
    raise ValueError("Unsupported integration provider")


def analyze_owned_channel(days: int = 90, timezone_name: str = "UTC") -> dict[str, Any]:
    """Turn first-party YouTube performance and upload history into explicit learning notes."""
    from backend.app import youtube_channel

    learning = youtube_channel.sync_channel_learning(days, timezone_name)
    videos = sorted(
        [v for v in learning["videos"] if v.get("privacy_status") == "public"],
        key=lambda v: v.get("views_per_day", 0), reverse=True,
    )
    sample = [{
        "title": v["title"], "published_at": v["published_at"],
        "weekday": v.get("published_weekday"), "hour": v.get("published_hour"),
        "views": v.get("views"), "views_per_day": v.get("views_per_day"),
        "average_view_percentage": v.get("average_view_percentage"),
        "average_view_duration": v.get("average_view_duration"),
        "likes": v.get("likes"), "comments": v.get("comments"),
    } for v in videos[:30]]
    prompt = (
        "You are the performance analyst for this creator's own YouTube channel. Analyze only "
        "the supplied first-party video and channel analytics. Return: (1) observed patterns in "
        "topics and title framing among stronger and weaker videos, (2) watch-performance signals "
        "where available, (3) upload weekday/hour patterns, (4) three controlled experiments for "
        "the next month, and (5) concrete guidance for future topic selection and scripts. "
        "Clearly separate measured observations from hypotheses. Do not claim causation, infer "
        "viewer demographics, or invent retention data. Treat views-per-day as a rough age-normalized "
        "signal, not a perfect comparison. Explain small-sample limitations.\n\n"
        + json.dumps({
            "channel": learning["channel"],
            "period_days": days,
            "daily_metrics": learning["daily"][-30:],
            "posting_recommendations": learning["posting_recommendations"],
            "public_video_sample": learning["public_video_sample"],
            "videos_ranked_by_views_per_day": sample,
        }, ensure_ascii=False)
    )
    analysis = gemini_text(prompt)
    return {
        "channel": learning["channel"], "period_days": days,
        "public_video_sample": learning["public_video_sample"],
        "posting_recommendations": learning["posting_recommendations"],
        "analysis": analysis,
        "limitations": learning["limitations"],
    }
