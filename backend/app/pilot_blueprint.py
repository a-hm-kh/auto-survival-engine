from __future__ import annotations

from collections import Counter
from statistics import median
from typing import Any
import re


def _words(value: str) -> list[str]:
    stop = {"the", "and", "for", "with", "from", "this", "that", "how", "why",
            "what", "when", "your", "you", "are", "was", "were", "into", "about",
            "best", "top", "new", "2024", "2025", "2026", "video", "shorts"}
    return [word.lower() for word in re.findall(r"[A-Za-z]{3,}", value)
            if word.lower() not in stop]


def build_pilot_blueprint(scan: dict[str, Any]) -> dict[str, Any]:
    """Create a small creator-side validation plan from one saved sub-niche scan."""
    if scan.get("scan_type") != "sub-niche":
        raise ValueError("A saved sub-niche research scan is required.")
    phrase = str(scan.get("sub_niche_phrase") or "").strip()
    if not phrase:
        raise ValueError("The saved sub-niche scan has no research phrase.")

    videos = [item for item in scan.get("videos", []) if isinstance(item, dict)]
    if not videos:
        raise ValueError("The saved sub-niche scan contains no usable videos.")

    titles = [str(item.get("title") or "") for item in videos if item.get("title")]
    counts = Counter(word for title in titles for word in set(_words(title)))
    recurring = [{"term": term, "video_count": count}
                 for term, count in counts.most_common(8) if count >= 2]

    shorts = [v for v in videos if isinstance(v.get("duration_seconds"), int)
              and 1 <= v["duration_seconds"] <= 180]
    long_form = [v for v in videos if isinstance(v.get("duration_seconds"), int)
                 and v["duration_seconds"] > 180]
    views_day = [float(v["views_per_day"]) for v in videos
                 if isinstance(v.get("views_per_day"), (int, float))]
    channels = {str(v.get("channel_id")) for v in videos if v.get("channel_id")}
    channel_counts = Counter(str(v.get("channel_title") or v.get("channel_id") or "Unknown")
                             for v in videos if v.get("channel_id") or v.get("channel_title"))
    competitors = [{"channel": name, "sampled_videos": count}
                   for name, count in channel_counts.most_common(5)]
    format_evidence = {
        "sampled_videos_under_or_equal_180_seconds": len(shorts),
        "sampled_videos_over_180_seconds": len(long_form),
        "videos_without_duration": len(videos) - len(shorts) - len(long_form),
        "note": "Duration buckets are only rough format-length proxies. They do not prove Shorts classification or audience preference."
    }

    concepts: list[dict[str, str]] = []
    angles = [
        ("Practical walkthrough", "Show one task from start to finish, including the result and the exact steps."),
        ("Mistake and correction", "Demonstrate a common failure, explain why it happens, then show a safer alternative."),
        ("Comparison test", "Compare two approaches using the same transparent criteria and a visible outcome."),
        ("Real-world case", "Build a clearly labelled example case and show the decisions, trade-offs, and result."),
        ("Beginner explanation", "Explain one difficult idea in plain English, with one concrete example."),
        ("Myth check", "Test one widely repeated claim and separate verified facts from uncertainty."),
    ]
    for index, (angle, description) in enumerate(angles, 1):
        concepts.append({
            "id": f"pilot-{index}",
            "angle": angle,
            "working_title": f"{phrase}: {angle.lower()}",
            "shorts_execution": "Create a 25–45 second standalone version: one hook, one useful point, one payoff.",
            "long_execution": "Create a 5–8 minute version only when the topic supports evidence, demonstration, and meaningful depth.",
            "description": description,
        })

    evidence = scan.get("evidence", {}) if isinstance(scan.get("evidence"), dict) else {}
    commercial = scan.get("commercial_signals", {}) if isinstance(scan.get("commercial_signals"), dict) else {}
    production = scan.get("production_feasibility", {}) if isinstance(scan.get("production_feasibility"), dict) else {}
    return {
        "status": "pilot-ready" if len(videos) >= 10 else "limited-sample",
        "source_scan_id": scan.get("id"),
        "niche_id": scan.get("niche_id"),
        "niche_name": scan.get("niche_name"),
        "sub_niche_phrase": phrase,
        "sample": {
            "video_count": len(videos),
            "distinct_channels": len(channels),
            "median_views_per_day": round(median(views_day), 1) if views_day else None,
            "evidence_confidence": evidence.get("confidence", "unknown"),
            "recurring_title_terms": recurring,
            "sampled_channels": competitors,
            "format_length_evidence": format_evidence,
        },
        "pilot_design": {
            "duration_days": 14,
            "shorts_count": 3,
            "long_form_count": 2,
            "concepts": concepts,
            "sequence": [
                "Choose three concepts that can be produced originally and legally with available assets.",
                "Publish three Shorts and two long-form pilots across 14 days; do not mass-produce before review.",
                "Record production minutes, direct cost, asset provenance, and any factual or copyright checks for every video.",
                "Review each format separately after sufficient impressions; compare retention, viewed-versus-swiped where available, click-through rate, and audience feedback.",
                "Decide whether to continue, reposition, or stop only after the pilot and a comparable observation window."
            ],
        },
        "risk_checks": [
            "Do not copy competitor scripts, footage, thumbnails, branding, or distinctive creative expression.",
            "Verify factual claims and source rights before publication.",
            "Avoid unsupported health, financial, legal, or safety claims.",
            "Do not interpret public views/day as expected views for a new channel.",
            "Do not infer revenue, RPM, or monetization eligibility from this sample."
        ],
        "commercial_language_sample": commercial,
        "production_supply_sample": production,
        "methodology": {
            "source": "Saved public YouTube sub-niche sample only; no new API calls.",
            "youtube_quota_used": 0,
            "limitations": [
                "This is a test design, not a forecast or a claim that the niche is profitable.",
                "The proposed titles are working-title templates, not verified search keywords.",
                "The 180-second duration boundary is a rough descriptive bucket, not proof of actual Shorts format.",
                "The creator must manually assess originality, production effort, rights, and audience response."
            ]
        }
    }
