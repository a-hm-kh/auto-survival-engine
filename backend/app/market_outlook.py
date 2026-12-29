"""Cross-source market outlook assembled from saved research evidence."""

from __future__ import annotations

from typing import Any


def _direction(value: float | int | None, threshold: float = 10.0) -> str:
    if value is None:
        return "unknown"
    if value >= threshold:
        return "rising"
    if value <= -threshold:
        return "declining"
    return "broadly-stable"


def build_market_outlook(
    niche_scans: list[dict[str, Any]],
    trend_scans: list[dict[str, Any]],
) -> dict[str, Any]:
    """Compare latest saved YouTube niche evidence with independent trend proxy.

    This deliberately avoids a single blended score: the sources measure
    different things and must remain visible as separate evidence streams.
    """
    first_passes = [
        item for item in niche_scans
        if item.get("result", {}).get("scan_type") in (None, "first-pass")
    ]
    first_passes.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    trends = sorted(trend_scans, key=lambda item: item.get("created_at", ""), reverse=True)
    latest_niche = first_passes[0] if first_passes else None
    prior_niche = first_passes[1] if len(first_passes) > 1 else None
    latest_trend = trends[0] if trends else None

    prior_scores: dict[str, float] = {}
    if prior_niche:
        for candidate in prior_niche.get("result", {}).get("candidates", []):
            score = candidate.get("opportunity_assessment", {}).get("exploratory_score")
            if score is not None:
                prior_scores[str(candidate.get("id"))] = float(score)

    trend_by_id: dict[str, dict[str, Any]] = {}
    if latest_trend:
        for topic in latest_trend.get("result", {}).get("topics", []):
            trend_by_id[str(topic.get("id"))] = topic

    rows: list[dict[str, Any]] = []
    for candidate in (latest_niche or {}).get("result", {}).get("candidates", []):
        niche_id = str(candidate.get("id"))
        current_score = candidate.get("opportunity_assessment", {}).get("exploratory_score")
        previous_score = prior_scores.get(niche_id)
        score_change = (
            round(float(current_score) - previous_score, 1)
            if current_score is not None and previous_score is not None else None
        )
        youtube_direction = _direction(score_change, threshold=5.0)
        trend = trend_by_id.get(niche_id)
        attention_change = (
            trend.get("latest_three_months_vs_previous_three_percent")
            if trend and trend.get("status") == "available" else None
        )
        annual_change = (
            trend.get("latest_three_months_year_over_year_percent")
            if trend and trend.get("status") == "available" else None
        )
        attention_direction = _direction(attention_change)
        if youtube_direction == "rising" and attention_direction == "rising":
            alignment = "positive-signals-align"
        elif youtube_direction == "declining" and attention_direction == "declining":
            alignment = "negative-signals-align"
        elif youtube_direction in ("rising", "declining") and attention_direction in ("rising", "declining"):
            alignment = "signals-diverge"
        else:
            alignment = "insufficient-comparable-history"
        rows.append({
            "id": niche_id,
            "name": candidate.get("name", niche_id),
            "exploratory_score": current_score,
            "previous_exploratory_score": previous_score,
            "youtube_score_change_points": score_change,
            "youtube_sample_direction": youtube_direction,
            "independent_attention_change_percent": attention_change,
            "independent_attention_year_over_year_percent": annual_change,
            "independent_attention_direction": attention_direction,
            "cross_source_alignment": alignment,
            "evidence_confidence": candidate.get("evidence", {}).get("confidence", "unknown"),
            "sample_consistency": candidate.get("scan_consistency", {}).get("repeatability", "unknown"),
            "warnings": [
                "YouTube score change compares separate view-ranked query samples; it is not a time-series demand measurement.",
                "Wikipedia pageviews are an independent public-attention proxy, not YouTube search volume, buyer intent, or revenue.",
            ],
        })

    return {
        "status": "available" if latest_niche and latest_trend else "incomplete",
        "niche_scan_id": latest_niche.get("id") if latest_niche else None,
        "niche_scan_created_at": latest_niche.get("created_at") if latest_niche else None,
        "previous_niche_scan_created_at": prior_niche.get("created_at") if prior_niche else None,
        "trend_scan_id": latest_trend.get("id") if latest_trend else None,
        "trend_scan_created_at": latest_trend.get("created_at") if latest_trend else None,
        "candidate_count": len(rows),
        "candidates": rows,
        "methodology": {
            "sources": [
                "Saved YouTube public search and video-statistics niche scans",
                "Saved monthly English Wikipedia article pageviews",
            ],
            "rule": "No blended score is calculated because the sources measure different constructs. Directional alignment is shown only when both comparable changes exist.",
            "limitations": [
                "At least two first-pass YouTube scans are required to estimate score movement.",
                "A single saved independent trend scan can provide its recent and year-over-year pageview comparisons, but those remain attention proxies.",
                "Different search samples can move because of query ranking, sample composition, and timing.",
                "No competitor revenue, RPM, retention, CTR, or conversion data is inferred.",
            ],
        },
    }
