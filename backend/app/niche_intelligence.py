"""Evidence-led global English YouTube niche discovery.

The first pass uses public YouTube search/video statistics only. Scores are
relative screening signals, never estimates of revenue, CTR, retention or total
search volume. Search.list calls consume YouTube quota, so each run is bounded.
"""
from __future__ import annotations

import json
import math
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from statistics import median
from typing import Any

from backend.app import research

ROOT = Path(__file__).resolve().parents[2]
STORE = ROOT / "workspace" / "niche_intelligence" / "history.json"
WINDOW_DAYS = 365
HYPOTHESES = [
    ("history-mysteries", "Strange history and forgotten events", "strange history mysteries untold events"),
    ("science-wonders", "Science explained through strange discoveries", "strange science discoveries explained"),
    ("engineering-failures", "Engineering megastructures and failures", "engineering megastructures failures explained"),
    ("survival-stories", "True survival and extreme exploration", "true survival stories extreme exploration"),
    ("mysterious-places", "Mysterious places and unexplained locations", "mysterious places unexplained locations"),
    ("historical-what-if", "Historical what-if scenarios", "historical what if scenarios alternate history"),
    ("human-behavior", "Psychology and surprising human behavior", "human psychology behavior experiments explained"),
    ("technology-stories", "Technology history and future explained", "technology history future explained"),
    ("nature-extremes", "Extreme nature and animal survival", "extreme nature animal survival facts"),
    ("everyday-hidden-systems", "Hidden systems behind everyday life", "how everyday things work hidden systems explained"),
]


def _iso_cutoff(days: int = WINDOW_DAYS) -> str:
    return (datetime.now(timezone.utc) - timedelta(days=days)).isoformat().replace("+00:00", "Z")


def _duration_seconds(value: str) -> int | None:
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match:
        return None
    hours, minutes, seconds = (int(x or 0) for x in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def _fetch_sample(query: str, max_results: int) -> list[dict[str, Any]]:
    found = research._youtube_get("search", {
        "part": "snippet", "q": query, "type": "video", "order": "viewCount",
        "publishedAfter": _iso_cutoff(), "maxResults": max_results,
        "relevanceLanguage": "en", "regionCode": "US",
    })
    ids = [item.get("id", {}).get("videoId") for item in found.get("items", [])]
    ids = [video_id for video_id in ids if video_id]
    if not ids:
        return []
    stats = research._youtube_get("videos", {
        "part": "snippet,statistics,contentDetails", "id": ",".join(ids),
    })
    rows = []
    now = datetime.now(timezone.utc)
    for item in stats.get("items", []):
        snippet, statistics = item.get("snippet", {}), item.get("statistics", {})
        published = snippet.get("publishedAt", "")
        try:
            age_days = max(1.0, (now - datetime.fromisoformat(published.replace("Z", "+00:00"))).total_seconds() / 86400)
        except (ValueError, TypeError):
            age_days = None
        views = int(statistics.get("viewCount", 0))
        rows.append({
            "video_id": item.get("id", ""),
            "title": snippet.get("title", ""),
            "channel_title": snippet.get("channelTitle", ""),
            "channel_id": snippet.get("channelId", ""),
            "published_at": published,
            "views": views,
            "views_per_day": round(views / age_days, 2) if age_days else None,
            "duration_seconds": _duration_seconds(item.get("contentDetails", {}).get("duration", "")),
            "url": "https://www.youtube.com/watch?v=" + item.get("id", ""),
        })
    return rows


def _score(rows: list[dict[str, Any]]) -> tuple[float | None, str, dict[str, Any], dict[str, Any]]:
    rates = [row["views_per_day"] for row in rows if row.get("views_per_day") is not None]
    distinct = len({row.get("channel_id") for row in rows if row.get("channel_id")})
    med = median(rates) if rates else None
    # A relative, within-this-scan score. It deliberately avoids claiming a
    # universal market score; ranking is recalculated for each scan.
    raw = math.log1p(med) if med is not None else None
    sample_quality = {
        "sample_size": len(rows),
        "distinct_channels": distinct,
        "date_coverage_percent": round(100 * sum(bool(r.get("published_at")) for r in rows) / max(1, len(rows)), 1),
        "views_per_day_coverage_percent": round(100 * len(rates) / max(1, len(rows)), 1),
        "confidence_rule": "Low below 5 videos or 3 distinct channels; medium at 5 videos and 3 channels; high requires 8 videos and 5 channels.",
    }
    confidence = "low" if len(rows) < 5 or distinct < 3 else ("high" if len(rows) >= 8 and distinct >= 5 else "medium")
    components = {"median_public_views_per_day": round(med, 2) if med is not None else None}
    return raw, confidence, components, sample_quality


def _persist(result: dict[str, Any]) -> None:
    STORE.parent.mkdir(parents=True, exist_ok=True)
    try:
        existing = json.loads(STORE.read_text(encoding="utf-8")) if STORE.exists() else {"items": []}
    except (OSError, json.JSONDecodeError):
        existing = {"items": []}
    items = existing.get("items", [])
    items.insert(0, {"id": result["id"], "created_at": result["created_at"], "result": result})
    payload = {"items": items[:20]}
    temp = STORE.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    temp.replace(STORE)


def history(limit: int = 10) -> dict[str, Any]:
    if not STORE.exists():
        return {"items": []}
    try:
        data = json.loads(STORE.read_text(encoding="utf-8"))
        return {"items": data.get("items", [])[:max(1, min(limit, 20))]}
    except (OSError, json.JSONDecodeError):
        return {"items": [], "warning": "Saved research history could not be read."}


def discover(max_results: int = 5) -> dict[str, Any]:
    if not 5 <= max_results <= 10:
        raise ValueError("max_results must be between 5 and 10.")
    candidates = []
    failures = []
    for niche_id, name, query in HYPOTHESES:
        try:
            rows = _fetch_sample(query, max_results)
            raw, confidence, components, quality = _score(rows)
            candidates.append({
                "id": niche_id, "name": name, "query": query, "video_count": len(rows),
                "_raw_score": raw, "evidence": {
                    "provisional_score": None, "confidence": confidence,
                    "components": components, "sample_quality": quality,
                    "limitations": [
                        "YouTube search results are a ranked sample, not total demand or all competitors.",
                        "Views/day is a rough age-normalized signal; it is not retention, CTR, revenue or RPM.",
                    ],
                },
                "videos": sorted(rows, key=lambda x: x.get("views_per_day") or 0, reverse=True),
            })
        except Exception as exc:
            failures.append({"niche": name, "error": str(exc)[:300]})
            candidates.append({
                "id": niche_id, "name": name, "query": query, "video_count": 0,
                "_raw_score": None, "evidence": {
                    "provisional_score": None, "confidence": "unavailable",
                    "components": {"median_public_views_per_day": None},
                    "sample_quality": {"sample_size": 0, "distinct_channels": 0,
                                       "date_coverage_percent": 0, "views_per_day_coverage_percent": 0,
                                       "confidence_rule": "No sample returned."},
                    "limitations": ["Search failed: " + str(exc)[:240]],
                }, "videos": [],
            })
    valid = [item["_raw_score"] for item in candidates if item["_raw_score"] is not None]
    low, high = (min(valid), max(valid)) if valid else (0.0, 0.0)
    for item in candidates:
        raw = item.pop("_raw_score")
        item["evidence"]["provisional_score"] = (
            round(100 * (raw - low) / (high - low), 1) if raw is not None and high > low
            else (50.0 if raw is not None else None)
        )
    candidates.sort(key=lambda x: x["evidence"]["provisional_score"] if x["evidence"]["provisional_score"] is not None else -1, reverse=True)
    result = {
        "id": uuid.uuid4().hex, "scan_type": "first-pass",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "market": "Global", "language": "English", "formats": ["Shorts", "Long-form"],
        "candidate_count": len(candidates),
        "video_count": sum(item["video_count"] for item in candidates),
        "candidates": candidates,
        "methodology": {
            "status": "Exploratory screening only. Validate shortlisted niches with deep-dive research before deciding.",
            "quota_warning": "This scan makes up to 10 YouTube Search requests (about 1,000 quota units) plus video-statistics requests. Avoid repeated scans.",
            "failures": failures,
        },
        "next_research_needed": [
            "Run deep-dive on promising candidates to compare several query angles.",
            "Inspect recent upload consistency and channel concentration manually.",
            "Assess production effort, originality, factual risk and monetization suitability.",
            "Treat Shorts and long-form performance separately; public data cannot reveal CTR or retention.",
        ],
    }
    _persist(result)
    return result


def deep_dive(niche_id: str, max_results: int = 10) -> dict[str, Any]:
    if not 5 <= max_results <= 10:
        raise ValueError("max_results must be between 5 and 10.")
    niche = next((item for item in HYPOTHESES if item[0] == niche_id), None)
    if niche is None:
        raise ValueError("Unknown niche candidate.")
    _, name, base_query = niche
    variants = [
        base_query, base_query + " documentary",
        base_query + " explained story",
        base_query + " shorts",
        base_query + " documentary full episode",
    ]
    by_id: dict[str, dict[str, Any]] = {}
    failures = []
    for query in variants:
        try:
            for row in _fetch_sample(query, max_results):
                row.setdefault("matched_queries", []).append(query)
                if row["video_id"] in by_id:
                    by_id[row["video_id"]]["matched_queries"].append(query)
                else:
                    by_id[row["video_id"]] = row
        except Exception as exc:
            failures.append({"query": query, "error": str(exc)[:240]})
    videos = sorted(by_id.values(), key=lambda x: x.get("views_per_day") or 0, reverse=True)
    raw, confidence, components, quality = _score(videos)
    durations = [v["duration_seconds"] for v in videos if v.get("duration_seconds") is not None]
    buckets = {"short_under_60s": [], "short_61_to_180s": [], "long_over_180s": []}
    for video in videos:
        duration = video.get("duration_seconds")
        if duration is None:
            continue
        key = "short_under_60s" if duration <= 60 else ("short_61_to_180s" if duration <= 180 else "long_over_180s")
        buckets[key].append(video.get("views_per_day") or 0)
    summary = {}
    for key, values in buckets.items():
        summary[key] = {"video_count": len(values),
                        "share_percent": round(100 * len(values) / max(1, len(durations)), 1) if durations else None,
                        "median_views_per_day": round(median(values), 2) if values else None}
    # Repeated meaningful title tokens are leads for manual review, not keyword volume.
    stop = {"the","and","for","with","from","that","this","how","why","what","when","where","you","your","are","was","were","into","over","under","shorts","documentary","explained"}
    token_counts: dict[str, set[str]] = {}
    for video in videos:
        for token in set(re.findall(r"[a-z]{4,}", video.get("title", "").lower())) - stop:
            token_counts.setdefault(token, set()).add(video["video_id"])
    clusters = sorted(
        [{"term": term, "pattern_type": "term", "video_count": len(ids),
          "distinct_channels": len({by_id[vid].get("channel_id") for vid in ids})}
         for term, ids in token_counts.items() if len(ids) >= 2],
        key=lambda x: (x["video_count"], x["distinct_channels"]), reverse=True
    )[:25]
    result = {
        "id": uuid.uuid4().hex, "scan_type": "deep-dive", "niche_id": niche_id,
        "niche_name": name, "created_at": datetime.now(timezone.utc).isoformat(),
        "query_count": len(variants), "unique_video_count": len(videos),
        "evidence": {"provisional_score": round(100 * raw / (raw + 10), 1) if raw is not None else None,
                     "confidence": confidence, "components": components, "sample_quality": quality},
        "format_sample_summary": {"videos_with_duration": len(durations),
                                  "duration_unknown": len(videos) - len(durations),
                                  "duration_buckets": summary,
                                  "all_sample": {"median_views_per_day": round(median([v["views_per_day"] for v in videos if v.get("views_per_day") is not None]), 2) if any(v.get("views_per_day") is not None for v in videos) else None,
                                                 "distinct_channels": quality["distinct_channels"]},
                                  "warning": "Duration buckets are rough format proxies; views/day is not a measure of retention, CTR or revenue."},
        "topic_clusters": clusters, "topic_signals": clusters[:20],
        "videos": videos, "methodology": {
            "status": "Exploratory multi-query sample; query overlap and repeated title terms are leads, not measured keyword volume.",
            "quota_warning": "This deep-dive makes up to 5 YouTube Search requests (about 500 quota units) plus video-statistics requests.",
            "failures": failures,
        },
    }
    _persist(result)
    return result
