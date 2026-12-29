"""Conservative thumbnail experiment planning from owned-channel evidence.

Competitor pixels are descriptive references only. The engine never selects,
uploads, or replaces a thumbnail automatically and never claims causal lift.
"""
from __future__ import annotations

from collections import Counter
from typing import Any


def build_thumbnail_strategy(learning: dict[str, Any],
                             competitor_patterns: list[dict[str, Any]] | None = None,
                             min_variants: int = 2) -> dict[str, Any]:
    variants = learning.get("variants", []) if isinstance(learning, dict) else []
    eligible = [v for v in variants
                if v.get("evidence_status") == "minimum_sample_met"
                and isinstance(v.get("weighted_ctr"), (int, float))]
    colors: Counter[str] = Counter()
    brightness = []
    contrast = []
    analyzed = 0
    for sample in competitor_patterns or []:
        visual = sample.get("visual", {}) if isinstance(sample, dict) else {}
        if visual.get("status") != "analyzed":
            continue
        analyzed += 1
        brightness_value = visual.get("mean_luminance")
        contrast_value = visual.get("contrast_index")
        if isinstance(brightness_value, (int, float)):
            brightness.append(float(brightness_value))
        if isinstance(contrast_value, (int, float)):
            contrast.append(float(contrast_value))
        for color in visual.get("dominant_colors", []):
            if isinstance(color, str) and len(color) == 7 and color.startswith("#"):
                colors[color.upper()] += 1

    if len(eligible) >= min_variants:
        ranked = sorted(eligible, key=lambda x: x["weighted_ctr"], reverse=True)
        evidence_status = "owned_channel_minimums_met"
        own_observation = {
            "highest_observed_variant": ranked[0]["variant"],
            "highest_observed_ctr": ranked[0]["weighted_ctr"],
            "eligible_variants": len(eligible),
            "interpretation": "Descriptive association only; variants may have run on different videos and audiences."
        }
        next_step = (
            "Review the observed ranking, then run a manually controlled comparison. "
            "Change one visual variable at a time and keep topic, title and publication context as comparable as practical."
        )
    else:
        evidence_status = "insufficient_owned_channel_evidence"
        own_observation = {
            "eligible_variants": len(eligible),
            "required_variants": min_variants,
            "interpretation": "There is not enough owned-channel evidence to rank thumbnail variants."
        }
        next_step = (
            "Continue collecting reach reports and recording which variant was applied. "
            "Do not declare a winner or automate a replacement."
        )

    competitor_summary = {
        "analyzed_thumbnails": analyzed,
        "mean_luminance_average": round(sum(brightness) / len(brightness), 3) if brightness else None,
        "contrast_index_average": round(sum(contrast) / len(contrast), 3) if contrast else None,
        "frequent_colors": [{"color": color, "occurrences": count}
                            for color, count in colors.most_common(5)],
        "interpretation": "Descriptive public sample only; not evidence of CTR or causal design effectiveness."
    }
    return {
        "evidence_status": evidence_status,
        "owned_channel_observation": own_observation,
        "competitor_visual_reference": competitor_summary,
        "experiment_protocol": {
            "mode": "manual_review_required",
            "change_one_variable_at_a_time": True,
            "record_variant_before_exposure": True,
            "wait_for_sufficient_impressions": True,
            "review_and_rollback": True,
            "automatic_thumbnail_changes": False
        },
        "next_step": next_step,
        "limitations": (
            "Public competitor thumbnails do not expose competitor impressions or CTR. "
            "Observed owned-channel CTR differences are not randomized A/B evidence and may be confounded by topic, "
            "title, audience, traffic source, seasonality and video age. Use YouTube Studio native Test & Compare "
            "when available; this application does not claim API access to that feature."
        )
    }
