from __future__ import annotations

from typing import Any


def _scan_result(item: dict[str, Any]) -> dict[str, Any]:
    value = item.get("result", {})
    return value if isinstance(value, dict) else {}


def _score(result: dict[str, Any]) -> float | None:
    value = result.get("opportunity_assessment", {}).get("exploratory_score")
    return float(value) if value is not None else None


def build_decision_brief(
    niche_scans: list[dict[str, Any]],
    trend_scans: list[dict[str, Any]],
) -> dict[str, Any]:
    """Turn saved exploratory scans into a cautious next-research queue, not a niche verdict."""
    first_passes = [
        item for item in niche_scans
        if _scan_result(item).get("scan_type") in (None, "first-pass")
    ]
    first_passes.sort(key=lambda item: item.get("created_at", ""), reverse=True)
    latest = first_passes[0] if first_passes else None
    latest_result = _scan_result(latest or {})

    by_niche: dict[str, dict[str, Any]] = {}
    ordered_scans = sorted(niche_scans, key=lambda item: item.get("created_at", ""), reverse=True)
    for item in ordered_scans:
        result = _scan_result(item)
        niche_id = str(result.get("niche_id") or "")
        if not niche_id:
            continue
        scan_type = result.get("scan_type")
        if scan_type in ("deep-dive", "sub-niche"):
            key = "deep_dive" if scan_type == "deep-dive" else "sub_niche"
            by_niche.setdefault(niche_id, {}).setdefault(key, item)

    trends = sorted(trend_scans, key=lambda item: item.get("created_at", ""), reverse=True)
    trend_by_id: dict[str, dict[str, Any]] = {}
    if trends:
        for topic in _scan_result(trends[0]).get("topics", []):
            trend_by_id[str(topic.get("id"))] = topic

    rows: list[dict[str, Any]] = []
    for candidate in latest_result.get("candidates", []):
        niche_id = str(candidate.get("id") or "")
        assessment = candidate.get("opportunity_assessment", {})
        score = _score(candidate)
        confidence = str(candidate.get("evidence", {}).get("confidence", "none"))
        sample = candidate.get("evidence", {}).get("sample_quality", {})
        deep_item = by_niche.get(niche_id, {}).get("deep_dive")
        sub_item = by_niche.get(niche_id, {}).get("sub_niche")
        deep_result = _scan_result(deep_item or {})
        sub_result = _scan_result(sub_item or {})
        deep_score = _score(deep_result) if deep_item else None
        sub_score = _score(sub_result) if sub_item else None
        deep_count = int(deep_result.get("unique_video_count", 0) or 0)
        deep_confidence = str(deep_result.get("evidence", {}).get("confidence", "none"))
        sub_confidence = str(sub_result.get("evidence", {}).get("confidence", "none"))
        trend = trend_by_id.get(niche_id, {})
        trend_change = trend.get("latest_three_months_vs_previous_three_percent")
        trend_status = trend.get("status", "not-collected")

        blockers: list[str] = []
        reasons: list[str] = []
        if score is None:
            blockers.append("The first-pass sample did not support an exploratory score.")
        if confidence not in ("medium", "high"):
            blockers.append("First-pass evidence breadth or coverage is still low.")
        if int(sample.get("distinct_channels", 0) or 0) < 5:
            blockers.append("Fewer than five distinct channels were observed in the first-pass sample.")
        if not deep_item:
            blockers.append("No saved five-query deep dive exists for this niche.")
        elif deep_confidence not in ("medium", "high") or deep_count < 15:
            blockers.append("The deep-dive sample is still small or low-confidence.")
        if not sub_item:
            blockers.append("No independently formulated sub-niche test has been saved.")
        if trend_status != "available" or trend_change is None:
            blockers.append("Independent attention trend evidence is unavailable or incomplete.")

        if sub_item and sub_score is not None and sub_confidence in ("medium", "high"):
            status = "production-validation-next"
            reasons.append("A sub-niche test exists with at least medium sample confidence; the next check is a creator-side production and differentiation pilot.")
        elif deep_item and deep_score is not None and deep_confidence in ("medium", "high") and deep_count >= 15:
            status = "test-subniches"
            reasons.append("A broader five-query sample has enough breadth to justify testing specific recurring sub-niche leads.")
        elif score is not None and score >= 55 and confidence in ("medium", "high"):
            status = "deep-dive-recommended"
            reasons.append("The first-pass exploratory signal is relatively strong and sample quality is at least medium; verify it with query-diversified research.")
        else:
            status = "collect-more-evidence"
            reasons.append("Current evidence is not strong or broad enough to advance confidently.")

        if trend_status == "available" and trend_change is not None:
            reasons.append(f"Independent Wikipedia attention proxy changed {float(trend_change):+.1f}% in the latest three months versus the previous three; this is not YouTube demand or buyer intent.")
        elif trend_status == "available":
            reasons.append("Independent attention data exists, but its comparison window is incomplete.")
        else:
            reasons.append("No usable independent attention comparison is saved.")

        rows.append({
            "id": niche_id,
            "name": candidate.get("name", niche_id),
            "status": status,
            "first_pass_score": score,
            "first_pass_confidence": confidence,
            "first_pass_video_count": int(candidate.get("video_count", 0) or 0),
            "first_pass_distinct_channels": int(sample.get("distinct_channels", 0) or 0),
            "deep_dive_score": deep_score,
            "deep_dive_confidence": deep_confidence if deep_item else "not-run",
            "deep_dive_video_count": deep_count if deep_item else 0,
            "sub_niche_score": sub_score,
            "sub_niche_confidence": sub_confidence if sub_item else "not-run",
            "independent_attention_change_percent": trend_change,
            "reasons": reasons,
            "evidence_gaps": blockers,
            "next_action": {
                "deep-dive-recommended": "Run the five-query deep dive and compare channels, topic leads, and sample quality.",
                "test-subniches": "Choose two or three distinct observed topic leads and test each with five fresh query formulations.",
                "production-validation-next": "Create a small original pilot for both Shorts and long-form; measure time, asset availability, differentiation, and audience response before scaling.",
                "collect-more-evidence": "Improve sample breadth and independent trend coverage; do not make a channel commitment yet.",
            }[status],
        })

    priority = {"production-validation-next": 0, "test-subniches": 1, "deep-dive-recommended": 2, "collect-more-evidence": 3}
    rows.sort(key=lambda row: (priority[row["status"]], -(row["first_pass_score"] or 0)))
    return {
        "status": "available" if rows else "incomplete",
        "created_from_saved_research_only": True,
        "youtube_quota_used": 0,
        "first_pass_created_at": latest.get("created_at") if latest else None,
        "candidate_count": len(rows),
        "candidates": rows,
        "methodology": {
            "rule": "This is a research queue, not an automatic niche choice. It never labels a niche profitable or permanently rejects one.",
            "limitations": [
                "YouTube search samples are query-dependent and view-ranked, not representative market samples.",
                "Wikipedia pageviews are a public-attention proxy, not YouTube demand, purchase intent, or revenue.",
                "A sub-niche score does not prove that the creator can produce distinctive content at sustainable cost.",
                "Missing evidence is shown as a blocker rather than treated as a negative market signal.",
            ],
        },
    }
