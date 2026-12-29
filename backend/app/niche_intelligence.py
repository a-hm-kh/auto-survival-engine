from __future__ import annotations

import math
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any

from googleapiclient.discovery import build

from app import database, youtube_integration
from app.database import save_niche_scan

# Broad, English-language starting hypotheses. These are candidates to test, not
# a recommendation or a claim that the channel should stay in its old niche.
CANDIDATES: list[dict[str, str]] = [
    {"id": "ai-tools", "name": "AI tools and practical workflows", "query": "AI tools tutorials productivity workflows"},
    {"id": "personal-finance", "name": "Personal finance education", "query": "personal finance beginner education money tips"},
    {"id": "home-diy", "name": "Home DIY and practical repairs", "query": "home DIY repair tutorial beginner"},
    {"id": "history", "name": "History and documentary explainers", "query": "history documentary explained"},
    {"id": "science", "name": "Science and technology explainers", "query": "science technology explained documentary"},
    {"id": "automotive", "name": "Automotive ownership and maintenance", "query": "car maintenance repair tips explained"},
    {"id": "pets", "name": "Pet care and training", "query": "dog training pet care guide"},
    {"id": "outdoor", "name": "Outdoor skills and practical preparedness", "query": "outdoor skills wilderness preparedness"},
    {"id": "food", "name": "Budget cooking and food skills", "query": "budget cooking easy meals tutorial"},
    {"id": "language", "name": "Language learning", "query": "learn English language learning tips"},
]


def _parse_published(value: str) -> datetime | None:
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed
    except (ValueError, AttributeError):
        return None


def _parse_duration(value: str) -> int | None:
    match = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", value or "")
    if not match:
        return None
    hours, minutes, seconds = (int(part or 0) for part in match.groups())
    return hours * 3600 + minutes * 60 + seconds


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    if not ordered:
        return 0.0
    middle = len(ordered) // 2
    return ordered[middle] if len(ordered) % 2 else (ordered[middle - 1] + ordered[middle]) / 2


def _percentile(values: list[float], percentile: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    position = (len(ordered) - 1) * percentile
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return round(ordered[lower], 1)
    fraction = position - lower
    return round(ordered[lower] * (1 - fraction) + ordered[upper] * fraction, 1)


def _format_sample_summary(videos: list[dict[str, Any]]) -> dict[str, Any]:
    # Duration buckets are rough proxies; duration cannot prove actual Shorts format.
    known = [video for video in videos if video.get("duration_seconds") is not None]
    buckets = {
        "short_under_60s": [v for v in known if v["duration_seconds"] <= 60],
        "short_61_to_180s": [v for v in known if 60 < v["duration_seconds"] <= 180],
        "longer_than_180s": [v for v in known if v["duration_seconds"] > 180],
    }
    summary: dict[str, Any] = {
        "videos_with_duration": len(known),
        "duration_unknown": len(videos) - len(known),
        "duration_buckets": {},
        "all_sample": {},
    }
    for label, sample in buckets.items():
        daily = [float(v["views_per_day"]) for v in sample if v.get("views_per_day") is not None]
        summary["duration_buckets"][label] = {
            "video_count": len(sample),
            "share_percent": round(len(sample) / len(known) * 100, 1) if known else None,
            "median_views_per_day": _median(daily) if daily else None,
        }
    daily_all = [float(v["views_per_day"]) for v in videos if v.get("views_per_day") is not None]
    summary["all_sample"] = {
        "median_views_per_day": _median(daily_all) if daily_all else None,
        "p75_views_per_day": _percentile(daily_all, 0.75),
        "p90_views_per_day": _percentile(daily_all, 0.90),
        "median_views": _median([float(v.get("views", 0)) for v in videos]) if videos else None,
        "distinct_channels": len({v.get("channel_id") for v in videos if v.get("channel_id")}),
    }
    summary["warning"] = "Duration buckets are not authoritative Shorts/long-form labels; treat them as length proxies only."
    return summary



def commercial_intent_signals(videos: list[dict[str, Any]]) -> dict[str, Any]:
    """Count observable commercial language without estimating revenue or buyer intent."""
    disclosure_patterns = {
        "sponsorship": r"\b(sponsor|sponsored|sponsorship|paid partnership)\b",
        "affiliate": r"\b(affiliate|commission)\b",
        "discount_code": r"\b(discount code|coupon|promo code|use code)\b",
        "advertisement": r"(#ad\b|\bpaid promotion\b|\badvertisement\b)",
    }
    offer_patterns = {
        "pricing_or_cost": r"\b(price|pricing|cost|cheap|budget)\b",
        "review_or_comparison": r"\b(review|reviews|compare|comparison|versus|\bvs\b)\b",
        "product_or_service": r"\b(product|products|service|services|software|tools?|apps?|course|template|subscription)\b",
        "purchase_action": r"\b(buy|purchase|order|download|sign up|subscribe)\b",
    }
    disclosure_counts = {key: 0 for key in disclosure_patterns}
    offer_counts = {key: 0 for key in offer_patterns}
    for video in videos:
        text_blob = f"{video.get('title', '')} {video.get('description', '')}".lower()
        for key, pattern in disclosure_patterns.items():
            if re.search(pattern, text_blob, flags=re.IGNORECASE):
                disclosure_counts[key] += 1
        for key, pattern in offer_patterns.items():
            if re.search(pattern, text_blob, flags=re.IGNORECASE):
                offer_counts[key] += 1
    total = len(videos)
    return {
        "sample_size": total,
        "videos_with_description": sum(bool(video.get("description")) for video in videos),
        "disclosure_marker_video_counts": disclosure_counts,
        "commercial_language_video_counts": offer_counts,
        "disclosure_marker_share_percent": {
            key: round(count / total * 100, 1) if total else None
            for key, count in disclosure_counts.items()
        },
        "commercial_language_share_percent": {
            key: round(count / total * 100, 1) if total else None
            for key, count in offer_counts.items()
        },
        "warning": (
            "These are keyword matches in sampled public titles/descriptions, not verified sponsorships, "
            "affiliate income, purchase intent, advertiser demand, RPM, or revenue. Absence of a marker "
            "does not mean a video or niche is not monetized."
        ),
    }



def production_feasibility_signals(videos: list[dict[str, Any]]) -> dict[str, Any]:
    """Describe observable topic supply and sample concentration; never predict workload."""
    now = datetime.now(timezone.utc)
    dated: list[tuple[dict[str, Any], datetime]] = []
    for video in videos:
        published = _parse_published(video.get("published_at", ""))
        if published:
            dated.append((video, published))
    recent_90 = [video for video, published in dated if 0 <= (now - published).days <= 90]
    recent_180 = [video for video, published in dated if 0 <= (now - published).days <= 180]
    active_months = {
        published.strftime("%Y-%m")
        for _, published in dated
        if 0 <= (now - published).days <= 180
    }
    channel_counts = Counter(
        video.get("channel_id")
        for video in videos
        if video.get("channel_id")
    )
    channel_total = sum(channel_counts.values())
    top_three_share = (
        round(sum(count for _, count in channel_counts.most_common(3)) / channel_total * 100, 1)
        if channel_total else None
    )
    return {
        "sample_size": len(videos),
        "dated_video_count": len(dated),
        "date_coverage_percent": round(len(dated) / len(videos) * 100, 1) if videos else None,
        "videos_published_last_90_days": len(recent_90),
        "videos_published_last_180_days": len(recent_180),
        "active_publication_months_last_180_days": len(active_months),
        "distinct_channels": len(channel_counts),
        "top_three_channel_sample_share_percent": top_three_share,
        "description_coverage_percent": round(
            sum(bool(video.get("description")) for video in videos) / len(videos) * 100, 1
        ) if videos else None,
        "duration_coverage_percent": round(
            sum(video.get("duration_seconds") is not None for video in videos) / len(videos) * 100, 1
        ) if videos else None,
        "interpretation": (
            "Recent publication counts and channel spread are observable supply proxies only. "
            "Search samples are view-ranked and query-dependent, so they cannot establish total topic supply, "
            "a reliable upload cadence, production hours, production cost, visual asset availability, "
            "copyright clearance, or whether this creator can make the content."
        ),
    }

def score_evidence(videos: list[dict[str, Any]]) -> dict[str, Any]:
    """Produce a transparent first-pass score from public YouTube observations.

    Search results are relevance- and view-ranked, so the scores are directional
    discovery signals only. They are not market-size, growth, RPM, or causal claims.
    """
    if not videos:
        return {
            "provisional_score": None, "confidence": "none",
            "components": {}, "limitations": ["No public videos were returned."],
        }

    views_per_day = [float(v["views_per_day"]) for v in videos if v.get("views_per_day") is not None]
    channel_ids = [str(v.get("channel_id") or "") for v in videos if v.get("channel_id")]
    channel_counts = Counter(channel_ids)
    top_three_share = (
        sum(count for _, count in channel_counts.most_common(3)) / len(channel_ids)
        if channel_ids else 1.0
    )
    recent_cutoff = datetime.now(timezone.utc).timestamp() - 90 * 86400
    recent_count = 0
    dated_count = 0
    for video in videos:
        published = _parse_published(video.get("published_at", ""))
        if published:
            dated_count += 1
            if published.timestamp() >= recent_cutoff:
                recent_count += 1

    median_vpd = _median(views_per_day)
    # Log scaling prevents a single viral result from dominating the score.
    demand = min(100.0, round(math.log10(median_vpd + 1) * 25, 1))
    channel_diversity = min(100.0, len(set(channel_ids)) / max(1, len(videos)) * 100)
    competition_opportunity = round(max(0.0, min(100.0, (100 - top_three_share * 100) * 0.65 + channel_diversity * 0.35)), 1)
    recency_signal = round(recent_count / dated_count * 100, 1) if dated_count else None
    dated_coverage = round(dated_count / len(videos) * 100, 1)
    views_coverage = round(len(views_per_day) / len(videos) * 100, 1)
    distinct_channels = len(set(channel_ids))
    # Confidence reflects sample breadth and source coverage, not statistical certainty.
    if len(videos) >= 40 and distinct_channels >= 10 and dated_coverage >= 80 and views_coverage >= 80:
        sample_confidence = "high"
    elif len(videos) >= 15 and distinct_channels >= 5 and dated_coverage >= 60 and views_coverage >= 60:
        sample_confidence = "medium"
    else:
        sample_confidence = "low"

    return {
        "provisional_score": round(demand * 0.55 + competition_opportunity * 0.45, 1),
        "confidence": sample_confidence,
        "sample_quality": {
            "sample_size": len(videos),
            "distinct_channels": distinct_channels,
            "date_coverage_percent": dated_coverage,
            "views_per_day_coverage_percent": views_coverage,
            "confidence_rule": "High: 40+ videos, 10+ channels, and >=80% date/views coverage. Medium: 15+ videos, 5+ channels, and >=60% coverage. Otherwise low.",
        },
        "components": {
            "public_demand_signal": demand,
            "competitive_opportunity_signal": competition_opportunity,
            "recent_upload_share_90d": recency_signal,
            "median_public_views_per_day": round(median_vpd, 1),
            "distinct_channels_in_sample": distinct_channels,
            "top_three_channel_video_share": round(top_three_share * 100, 1),
            "sample_size": len(videos),
        },
        "limitations": [
            "YouTube search results are ranked and are not a representative sample of the whole market.",
            "Public views do not reveal competitor retention, CTR, revenue, RPM, or subscriber conversion.",
            "A 90-day upload share in this small sample is not a trend-growth measurement.",
            "Monetization potential, production cost, and long-term stability are not scored in this first pass.",
            "Scores are discovery signals, not forecasts or proof of demand.",
        ],
    }


def apply_scan_consistency(candidates: list[dict[str, Any]], previous_scans: list[dict[str, Any]]) -> None:
    """Attach cross-run consistency metadata using only earlier first-pass scans."""
    history: dict[str, list[float]] = {}
    for scan in previous_scans:
        result = scan.get("result", {})
        if result.get("scan_type") not in (None, "first-pass"):
            continue
        for prior in result.get("candidates", []):
            assessment = prior.get("opportunity_assessment", {})
            score = assessment.get("exploratory_score")
            if score is not None:
                history.setdefault(str(prior.get("id")), []).append(float(score))

    for candidate in candidates:
        current = candidate.get("opportunity_assessment", {}).get("exploratory_score")
        previous = history.get(str(candidate.get("id")), [])[:5]
        observations = ([float(current)] if current is not None else []) + previous
        if observations:
            median_score = round(_median(observations), 1)
            spread = round(max(observations) - min(observations), 1)
        else:
            median_score = None
            spread = None
        enough_repeats = len(observations) >= 3
        ranking_score = None
        if current is not None:
            if enough_repeats:
                ranking_score = round(
                    max(0.0, min(100.0, float(current) * 0.7 + median_score * 0.3 - min(20.0, spread * 0.2))),
                    1,
                )
            else:
                ranking_score = round(float(current), 1)
        candidate["scan_consistency"] = {
            "observations": len(observations),
            "previous_scans_used": len(previous),
            "median_exploratory_score": median_score,
            "score_range": spread,
            "repeatability": (
                "repeatable-in-observed-scans" if enough_repeats and spread <= 15
                else "variable-across-observed-scans" if enough_repeats
                else "insufficient-repeat-scans"
            ),
            "ranking_score": ranking_score,
            "warning": "Repeated scans reuse the same broad query strategy and are not independent samples; consistency is a robustness check, not statistical validation.",
        }


def discover_niches(max_results: int = 5) -> dict[str, Any]:
    if not 5 <= max_results <= 25:
        raise ValueError("max_results must be between 5 and 25.")
    credentials = youtube_integration._credentials()
    if credentials is None:
        raise RuntimeError("Connect your YouTube account in Settings before running niche discovery.")

    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    candidates: list[dict[str, Any]] = []
    total_videos = 0
    for candidate in CANDIDATES:
        search = youtube.search().list(
            part="snippet", q=candidate["query"], type="video",
            order="viewCount", maxResults=max_results,
        ).execute()
        found: dict[str, dict[str, Any]] = {}
        for item in search.get("items", []):
            video_id = item.get("id", {}).get("videoId")
            if not video_id:
                continue
            snippet = item.get("snippet", {})
            found[video_id] = {
                "video_id": video_id,
                "title": snippet.get("title", ""),
                "channel_id": snippet.get("channelId", ""),
                "channel_title": snippet.get("channelTitle", ""),
                "published_at": snippet.get("publishedAt", ""),
            }

        videos: list[dict[str, Any]] = []
        ids = list(found)
        for offset in range(0, len(ids), 50):
            response = youtube.videos().list(
                part="snippet,statistics,contentDetails", id=",".join(ids[offset:offset + 50]),
            ).execute()
            for item in response.get("items", []):
                base = found.get(item["id"], {})
                stats = item.get("statistics", {})
                published = item.get("snippet", {}).get("publishedAt", base.get("published_at", ""))
                published_dt = _parse_published(published)
                age_days = max(1, (datetime.now(timezone.utc) - published_dt).days) if published_dt else None
                views = int(stats.get("viewCount", 0))
                videos.append({
                    **base,
                    "title": item.get("snippet", {}).get("title", base.get("title", "")),
                    "description": (item.get("snippet", {}).get("description", "") or "")[:4000],
                    "published_at": published,
                    "views": views,
                    "views_per_day": round(views / age_days, 1) if age_days else None,
                    "duration_seconds": _parse_duration(item.get("contentDetails", {}).get("duration", "")),
                    "url": f"https://www.youtube.com/watch?v={item['id']}",
                })
        total_videos += len(videos)
        evidence = score_evidence(videos)
        candidates.append({
            **candidate,
            "video_count": len(videos),
            "videos": sorted(videos, key=lambda v: v["views"], reverse=True),
            "evidence": evidence,
            "commercial_signals": commercial_intent_signals(videos),
            "production_feasibility": production_feasibility_signals(videos),
            "opportunity_assessment": opportunity_assessment(videos, evidence, commercial_intent_signals(videos), production_feasibility_signals(videos)),
        })

    previous_scans = database.fetch_niche_scans(limit=20)
    apply_scan_consistency(candidates, previous_scans)
    candidates.sort(
        key=lambda item: item.get("scan_consistency", {}).get("ranking_score")
        if item.get("scan_consistency", {}).get("ranking_score") is not None else -1,
        reverse=True,
    )
    result = {
        "market": "global",
        "language": "English",
        "formats": ["shorts", "long-form"],
        "risk_profile": "balanced",
        "candidate_count": len(candidates),
        "video_count": total_videos,
        "candidates": candidates,
        "methodology": {
            "version": "first-pass-1",
            "source": "YouTube Data API public search and video statistics",
            "query_strategy": "one broad English-language discovery query per candidate",
            "quota_warning": "Each candidate uses one YouTube search.list request (typically 100 quota units), plus video enrichment.",
            "status": "exploratory; not sufficient to lock a channel niche",
        },
        "next_research_needed": [
            "Validate demand and seasonality with an independent trends source.",
            "Expand each promising candidate into multiple sub-niches and query variants.",
            "Measure competition across a larger and less search-biased video sample.",
            "Validate monetization assumptions using public advertiser/category evidence; do not invent RPM.",
            "Estimate production workload and repeatability for Shorts and long-form separately.",
        ],
    }
    run_id = save_niche_scan(result)
    return {"id": run_id, "created_at": datetime.now(timezone.utc).isoformat(), **result}



def _build_topic_clusters(videos: list[dict[str, Any]], title_terms: Counter) -> list[dict[str, Any]]:
    """Extract recurring one- and two-word title patterns from the observed sample."""
    stop_words = {
        "the", "and", "for", "with", "how", "why", "what", "you", "your",
        "this", "that", "from", "are", "was", "have", "has", "best", "top",
        "guide", "video", "shorts", "explained", "tutorial", "into", "about",
        "using", "use", "new", "2024", "2025", "2026",
    }
    tokenized: list[tuple[dict[str, Any], list[str]]] = []
    phrase_counts: Counter = Counter()
    for video in videos:
        words = re.findall(r"[a-z0-9]{3,}", video.get("title", "").lower())
        filtered = [word for word in words if word not in stop_words]
        tokenized.append((video, words))
        phrase_counts.update(
            f"{left} {right}"
            for left, right in zip(filtered, filtered[1:])
            if left != right
        )

    candidates = [(term, "phrase") for term, count in phrase_counts.most_common(40) if count >= 2]
    candidates += [(term, "term") for term, count in title_terms.most_common(30) if count >= 2]
    topic_clusters: list[dict[str, Any]] = []
    seen: set[str] = set()
    for term, pattern_type in candidates:
        if term in seen:
            continue
        seen.add(term)
        parts = term.split()
        matching = []
        for video, words in tokenized:
            if pattern_type == "phrase":
                if any(words[index:index + len(parts)] == parts for index in range(len(words) - len(parts) + 1)):
                    matching.append(video)
            elif term in words:
                matching.append(video)
        if len(matching) < 2:
            continue
        daily = [float(video["views_per_day"]) for video in matching if video.get("views_per_day") is not None]
        topic_clusters.append({
            "term": term,
            "pattern_type": pattern_type,
            "video_count": len(matching),
            "distinct_channels": len({video.get("channel_id") for video in matching if video.get("channel_id")}),
            "median_views_per_day": _median(daily) if daily else None,
            "example_titles": [video.get("title", "") for video in sorted(matching, key=lambda item: item.get("views", 0), reverse=True)[:3]],
        })
    topic_clusters.sort(key=lambda item: (item["video_count"], item["distinct_channels"], item["median_views_per_day"] or 0, item["pattern_type"] == "phrase"), reverse=True)
    return topic_clusters[:20]



def competitor_and_gap_signals(videos: list[dict[str, Any]], topic_clusters: list[dict[str, Any]]) -> dict[str, Any]:
    """Summarize observed competitors and cautiously flag under-covered sample topics."""
    grouped: dict[str, list[dict[str, Any]]] = {}
    for video in videos:
        channel_id = video.get("channel_id")
        if channel_id:
            grouped.setdefault(str(channel_id), []).append(video)

    competitors = []
    for channel_id, sample in grouped.items():
        daily = [float(item["views_per_day"]) for item in sample if item.get("views_per_day") is not None]
        competitors.append({
            "channel_id": channel_id,
            "channel_title": next((item.get("channel_title") for item in sample if item.get("channel_title")), channel_id),
            "sampled_video_count": len(sample),
            "median_views_per_day": round(_median(daily), 1) if daily else None,
            "top_sampled_video": max(sample, key=lambda item: item.get("views", 0)).get("title", ""),
        })
    competitors.sort(key=lambda item: (item["median_views_per_day"] or 0, item["sampled_video_count"]), reverse=True)

    all_daily = [float(item["views_per_day"]) for item in videos if item.get("views_per_day") is not None]
    baseline = _median(all_daily) if all_daily else None
    channel_count = len(grouped)
    max_coverage = max(2, math.ceil(channel_count * 0.25)) if channel_count else 0
    opportunities = []
    for cluster in topic_clusters:
        topic_channels = int(cluster.get("distinct_channels") or 0)
        topic_daily = cluster.get("median_views_per_day")
        if (
            cluster.get("video_count", 0) >= 2
            and topic_channels >= 2
            and topic_channels <= max_coverage
            and baseline is not None
            and topic_daily is not None
            and float(topic_daily) > baseline
        ):
            opportunities.append({
                "term": cluster["term"],
                "pattern_type": cluster.get("pattern_type", "term"),
                "sampled_videos": cluster["video_count"],
                "observed_channels": topic_channels,
                "median_views_per_day": topic_daily,
                "sample_median_views_per_day": round(baseline, 1),
                "signal": "above-sample-median-with-limited-channel-coverage",
            })
    opportunities.sort(key=lambda item: (item["median_views_per_day"], -item["observed_channels"]), reverse=True)
    return {
        "competitors": competitors[:20],
        "competitor_channel_count": channel_count,
        "sample_median_views_per_day": round(baseline, 1) if baseline is not None else None,
        "observed_content_opportunities": opportunities[:10],
        "warning": (
            "Competitor rankings and topic opportunities describe only this view-ranked, query-dependent sample. "
            "Limited channel coverage is not proof of an unmet market need; validate each lead with more queries, "
            "fresh samples, audience comments, and production tests before choosing a topic."
        ),
    }


def opportunity_assessment(
    videos: list[dict[str, Any]],
    evidence: dict[str, Any],
    commercial: dict[str, Any],
    production: dict[str, Any],
    competitor_analysis: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a transparent, exploratory score from observed proxies, never a market verdict."""
    weights = {
        "public_demand_proxy": 30,
        "competitive_opportunity_proxy": 20,
        "commercial_language_proxy": 15,
        "observed_supply_repeatability_proxy": 15,
        "observed_topic_opportunity_proxy": 20,
    }
    source_components = evidence.get("components", {})
    components: dict[str, dict[str, Any]] = {}

    demand = source_components.get("public_demand_signal")
    if demand is not None:
        components["public_demand_proxy"] = {
            "score": round(max(0.0, min(100.0, float(demand))), 1),
            "basis": "Log-scaled median public views/day in a view-ranked YouTube sample.",
        }
    competition = source_components.get("competitive_opportunity_signal")
    if competition is not None:
        components["competitive_opportunity_proxy"] = {
            "score": round(max(0.0, min(100.0, float(competition))), 1),
            "basis": "Channel diversity and top-three-channel concentration in the sampled results.",
        }

    offer_shares = commercial.get("commercial_language_share_percent", {})
    available_offer_shares = [float(value) for value in offer_shares.values() if value is not None]
    if available_offer_shares:
        components["commercial_language_proxy"] = {
            "score": round(sum(available_offer_shares) / len(available_offer_shares), 1),
            "basis": "Mean share of sampled titles/descriptions containing pricing, review, product/service, or purchase-action language; not revenue evidence.",
        }

    active_months = production.get("active_publication_months_last_180_days")
    recent_count = production.get("videos_published_last_180_days")
    distinct_channels = production.get("distinct_channels")
    if active_months is not None and recent_count is not None and distinct_channels is not None:
        supply_score = (
            min(100.0, float(active_months) / 6 * 50)
            + min(100.0, float(recent_count) / 20 * 100) * 0.30
            + min(100.0, float(distinct_channels) / 10 * 100) * 0.20
        )
        components["observed_supply_repeatability_proxy"] = {
            "score": round(supply_score, 1),
            "basis": "Recent active months (50%), sampled recent video count (30%), and distinct channels (20%); not a creator workload or cost estimate.",
        }

    if competitor_analysis is not None and competitor_analysis.get("sample_median_views_per_day") is not None:
        baseline = float(competitor_analysis["sample_median_views_per_day"])
        leads = competitor_analysis.get("observed_content_opportunities", [])
        ratios = [
            float(lead["median_views_per_day"]) / baseline
            for lead in leads
            if baseline > 0 and lead.get("median_views_per_day") is not None
        ]
        topic_score = min(100.0, max(0.0, (sum(ratios) / len(ratios) - 1) * 50)) if ratios else 0.0
        components["observed_topic_opportunity_proxy"] = {
            "score": round(topic_score, 1),
            "basis": "Relative views/day uplift for recurring topics with limited sampled channel coverage; zero means no qualifying lead was observed in this sample.",
        }

    required = {"public_demand_proxy", "competitive_opportunity_proxy"}
    enough_dimensions = len(components) >= 3 and required.issubset(components) and len(videos) >= 5
    used_weight = sum(weights[key] for key in components)
    weighted_score = (
        round(sum(components[key]["score"] * weights[key] for key in components) / used_weight, 1)
        if enough_dimensions and used_weight else None
    )
    return {
        "exploratory_score": weighted_score,
        "status": "exploratory-only" if weighted_score is not None else "insufficient-evidence",
        "component_count": len(components),
        "available_weight_percent": round(used_weight / sum(weights.values()) * 100, 1),
        "components": {
            key: {**value, "weight_percent": weights[key]}
            for key, value in components.items()
        },
        "missing_components": [key for key in weights if key not in components],
        "interpretation": (
            "This weighted score ranks research leads only. Its inputs are biased public-sample proxies, "
            "commercial language is not verified monetization, and publication supply is not production feasibility. "
            "It is not a forecast, market-size estimate, RPM estimate, or automatic niche decision."
        ),
        "scoring_rule": (
            "Weights: public demand 30%, competition 20%, commercial language 15%, observed supply 15%, "
            "observed topic opportunities 20%. Missing dimensions are excluded and remaining weights renormalized. "
            "A score is withheld unless at least five videos and three dimensions including demand and competition are available."
        ),
    }


DEEP_DIVE_QUERIES: dict[str, list[str]] = {
    "ai-tools": [
        "AI automation workflows for small business",
        "AI tools for creators video editing",
        "AI productivity tools tutorials",
        "AI agents practical use cases",
        "free AI tools comparison tutorial",
    ],
    "personal-finance": [
        "budgeting for beginners practical guide",
        "saving money low income strategies",
        "credit score explained education",
        "personal finance mistakes explained",
        "side income financial literacy",
    ],
    "home-diy": [
        "DIY home repair beginner tutorial",
        "home maintenance how to guide",
        "small apartment DIY improvement",
        "tool basics home repair",
        "common household repairs explained",
    ],
    "history": [
        "historical mysteries documentary",
        "forgotten history explained",
        "ancient history documentary",
        "military history explained",
        "historical events short documentary",
    ],
    "science": [
        "science explained everyday phenomena",
        "engineering technology explained",
        "space science documentary",
        "medical science explained education",
        "physics experiments explained",
    ],
    "automotive": [
        "car maintenance beginner guide",
        "used car buying advice explained",
        "car problems symptoms diagnosis",
        "automotive technology explained",
        "car ownership cost saving tips",
    ],
    "pets": [
        "dog training beginner guide",
        "cat behavior explained",
        "pet health education",
        "puppy training practical tips",
        "common dog behavior problems",
    ],
    "outdoor": [
        "camping skills beginner guide",
        "wilderness navigation skills",
        "outdoor gear reviews practical",
        "hiking safety skills",
        "bushcraft skills tutorial",
    ],
    "food": [
        "budget meal prep tutorial",
        "cheap healthy cooking recipes",
        "beginner cooking techniques explained",
        "food storage safety education",
        "easy meals limited ingredients",
    ],
    "language": [
        "English pronunciation lessons",
        "English listening practice stories",
        "English grammar explained simply",
        "English vocabulary practical phrases",
        "English speaking confidence practice",
    ],
}



def research_subniche(niche_id: str, phrase: str, max_results: int = 10) -> dict[str, Any]:
    """Test one observed title phrase with independent query formulations."""
    if not 5 <= max_results <= 25:
        raise ValueError("max_results must be between 5 and 25.")
    candidate = next((item for item in CANDIDATES if item["id"] == niche_id), None)
    if candidate is None:
        raise ValueError("Unknown niche id.")
    clean_phrase = " ".join(phrase.strip().split())
    if not 3 <= len(clean_phrase) <= 60 or len(clean_phrase.split()) > 8:
        raise ValueError("phrase must contain 3–60 characters and no more than 8 words.")
    credentials = youtube_integration._credentials()
    if credentials is None:
        raise RuntimeError("Connect your YouTube account in Settings before running niche research.")

    queries = [
        clean_phrase,
        f"{clean_phrase} tutorial",
        f"{clean_phrase} for beginners",
        f"{clean_phrase} mistakes and tips",
        f"{clean_phrase} comparison and review",
    ]
    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    discovered: dict[str, dict[str, Any]] = {}
    query_results: list[dict[str, Any]] = []
    for query in queries:
        response = youtube.search().list(
            part="snippet", q=query, type="video", order="viewCount", maxResults=max_results,
        ).execute()
        ids: list[str] = []
        for item in response.get("items", []):
            video_id = item.get("id", {}).get("videoId")
            if not video_id:
                continue
            ids.append(video_id)
            snippet = item.get("snippet", {})
            discovered.setdefault(video_id, {
                "video_id": video_id, "title": snippet.get("title", ""),
                "channel_id": snippet.get("channelId", ""),
                "channel_title": snippet.get("channelTitle", ""),
                "published_at": snippet.get("publishedAt", ""), "matched_queries": [],
            })
            if query not in discovered[video_id]["matched_queries"]:
                discovered[video_id]["matched_queries"].append(query)
        query_results.append({"query": query, "returned_video_ids": ids})

    videos: list[dict[str, Any]] = []
    all_ids = list(discovered)
    for offset in range(0, len(all_ids), 50):
        response = youtube.videos().list(
            part="snippet,statistics,contentDetails", id=",".join(all_ids[offset:offset + 50]),
        ).execute()
        for item in response.get("items", []):
            base = discovered.get(item["id"], {})
            stats = item.get("statistics", {})
            published = item.get("snippet", {}).get("publishedAt", base.get("published_at", ""))
            published_dt = _parse_published(published)
            age_days = max(1, (datetime.now(timezone.utc) - published_dt).days) if published_dt else None
            views = int(stats.get("viewCount", 0))
            videos.append({
                **base, "title": item.get("snippet", {}).get("title", base.get("title", "")),
                "description": (item.get("snippet", {}).get("description", "") or "")[:4000],
                "published_at": published, "views": views,
                "views_per_day": round(views / age_days, 1) if age_days else None,
                "duration_seconds": _parse_duration(item.get("contentDetails", {}).get("duration", "")),
                "url": f"https://www.youtube.com/watch?v={item['id']}",
            })

    result = {
        "scan_type": "sub-niche", "niche_id": niche_id, "niche_name": candidate["name"],
        "sub_niche_phrase": clean_phrase, "market": "global", "language": "English",
        "query_count": len(queries), "unique_video_count": len(videos),
        "videos": sorted(videos, key=lambda video: video["views"], reverse=True),
        "evidence": score_evidence(videos), "format_sample_summary": _format_sample_summary(videos),
        "commercial_signals": commercial_intent_signals(videos),
        "production_feasibility": production_feasibility_signals(videos),
        "opportunity_assessment": opportunity_assessment(videos, score_evidence(videos), commercial_intent_signals(videos), production_feasibility_signals(videos)),
        "query_results": query_results,
        "methodology": {
            "version": "sub-niche-1", "source": "YouTube Data API public search and video statistics",
            "quota_warning": "This sub-niche check makes five search.list requests (typically 500 quota units), plus video-stat enrichment.",
            "limitations": [
                "The phrase was selected from sampled video titles, not a measured keyword-volume dataset.",
                "Search results are view-ranked and query-dependent, not a representative sample.",
                "Query overlap is descriptive and is not proof of audience demand.",
                "No competitor retention, CTR, revenue, RPM, or subscriber conversion is available.",
            ],
            "status": "exploratory sub-niche test; do not treat as a validated market or automatic niche recommendation",
        },
    }
    run_id = save_niche_scan(result)
    return {"id": run_id, "created_at": datetime.now(timezone.utc).isoformat(), **result}


def deep_dive_niche(niche_id: str, max_results: int = 10) -> dict[str, Any]:
    """Run a query-diversified second-stage scan for one candidate niche."""
    if not 5 <= max_results <= 25:
        raise ValueError("max_results must be between 5 and 25.")
    candidate = next((item for item in CANDIDATES if item["id"] == niche_id), None)
    if candidate is None:
        raise ValueError("Unknown niche id.")
    credentials = youtube_integration._credentials()
    if credentials is None:
        raise RuntimeError("Connect your YouTube account in Settings before running niche research.")

    youtube = build("youtube", "v3", credentials=credentials, cache_discovery=False)
    discovered: dict[str, dict[str, Any]] = {}
    query_results: list[dict[str, Any]] = []
    for query in DEEP_DIVE_QUERIES[niche_id]:
        response = youtube.search().list(
            part="snippet", q=query, type="video", order="viewCount", maxResults=max_results,
        ).execute()
        ids: list[str] = []
        for item in response.get("items", []):
            video_id = item.get("id", {}).get("videoId")
            if not video_id:
                continue
            ids.append(video_id)
            snippet = item.get("snippet", {})
            discovered.setdefault(video_id, {
                "video_id": video_id,
                "title": snippet.get("title", ""),
                "channel_id": snippet.get("channelId", ""),
                "channel_title": snippet.get("channelTitle", ""),
                "published_at": snippet.get("publishedAt", ""),
                "matched_queries": [],
            })
            if query not in discovered[video_id]["matched_queries"]:
                discovered[video_id]["matched_queries"].append(query)
        query_results.append({"query": query, "returned_video_ids": ids})

    videos: list[dict[str, Any]] = []
    all_ids = list(discovered)
    for offset in range(0, len(all_ids), 50):
        response = youtube.videos().list(
            part="snippet,statistics,contentDetails", id=",".join(all_ids[offset:offset + 50]),
        ).execute()
        for item in response.get("items", []):
            base = discovered.get(item["id"], {})
            stats = item.get("statistics", {})
            published = item.get("snippet", {}).get("publishedAt", base.get("published_at", ""))
            published_dt = _parse_published(published)
            age_days = max(1, (datetime.now(timezone.utc) - published_dt).days) if published_dt else None
            views = int(stats.get("viewCount", 0))
            videos.append({
                **base,
                "title": item.get("snippet", {}).get("title", base.get("title", "")),
                "description": (item.get("snippet", {}).get("description", "") or "")[:4000],
                "published_at": published,
                "views": views,
                "views_per_day": round(views / age_days, 1) if age_days else None,
                "duration_seconds": _parse_duration(item.get("contentDetails", {}).get("duration", "")),
                "url": f"https://www.youtube.com/watch?v={item['id']}",
            })

    title_terms = Counter()
    for video in videos:
        words = re.findall(r"[a-z0-9]{3,}", video.get("title", "").lower())
        title_terms.update(word for word in words if word not in {
            "the", "and", "for", "with", "how", "why", "what", "you", "your",
            "this", "that", "from", "are", "was", "have", "has", "best", "top",
            "guide", "video", "shorts", "explained", "tutorial",
        })
    topic_clusters = _build_topic_clusters(videos, title_terms)
    competitor_analysis = competitor_and_gap_signals(videos, topic_clusters)
    result = {
        "scan_type": "deep-dive",
        "niche_id": niche_id,
        "niche_name": candidate["name"],
        "market": "global",
        "language": "English",
        "formats": ["shorts", "long-form"],
        "query_count": len(DEEP_DIVE_QUERIES[niche_id]),
        "unique_video_count": len(videos),
        "videos": sorted(videos, key=lambda video: video["views"], reverse=True),
        "evidence": score_evidence(videos),
        "format_sample_summary": _format_sample_summary(videos),
        "commercial_signals": commercial_intent_signals(videos),
        "production_feasibility": production_feasibility_signals(videos),
        "query_results": query_results,
        "topic_signals": [{"term": term, "occurrences": count} for term, count in title_terms.most_common(20)],
        "topic_clusters": topic_clusters,
        "competitor_analysis": competitor_analysis,
        "opportunity_assessment": opportunity_assessment(videos, score_evidence(videos), commercial_intent_signals(videos), production_feasibility_signals(videos), competitor_analysis),
        "methodology": {
            "version": "deep-dive-1",
            "source": "YouTube Data API public search and video statistics",
            "quota_warning": "This deep dive makes five search.list requests (typically 500 quota units), plus one or more video-stat enrichment requests.",
            "limitations": [
                "Search results are view-ranked and query-dependent, not a random sample.",
                "Repeated appearances are deduplicated; query overlap is retained as a relevance signal, not proof of demand.",
                "Topic term frequency is descriptive of sampled titles, not a full keyword-volume measurement.",
                "No competitor retention, CTR, revenue, RPM, or subscriber conversion is available from these public results.",
            ],
            "status": "second-stage exploratory evidence; independent trend and monetization validation still required",
        },
    }
    run_id = save_niche_scan(result)
    return {"id": run_id, "created_at": datetime.now(timezone.utc).isoformat(), **result}
