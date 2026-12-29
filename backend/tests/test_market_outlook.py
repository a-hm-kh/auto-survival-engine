from app.market_outlook import build_market_outlook


def _scan(created_at, score, scan_type=None):
    result = {
        "candidates": [{
            "id": "ai-tools",
            "name": "AI tools",
            "opportunity_assessment": {"exploratory_score": score},
            "evidence": {"confidence": "medium"},
            "scan_consistency": {"repeatability": "repeatable-in-observed-scans"},
        }]
    }
    if scan_type:
        result["scan_type"] = scan_type
    return {"id": created_at, "created_at": created_at, "result": result}


def _trend(created_at, recent, annual, status="available"):
    return {
        "id": created_at,
        "created_at": created_at,
        "result": {
            "topics": [{
                "id": "ai-tools",
                "status": status,
                "latest_three_months_vs_previous_three_percent": recent,
                "latest_three_months_year_over_year_percent": annual,
            }]
        },
    }


def test_market_outlook_aligns_sources_without_blending_scores():
    result = build_market_outlook(
        niche_scans=[_scan("2026-12-20", 80), _scan("2026-11-20", 70)],
        trend_scans=[_trend("2026-12-21", 18.5, 24.0)],
    )
    row = result["candidates"][0]
    assert result["status"] == "available"
    assert row["youtube_score_change_points"] == 10.0
    assert row["youtube_sample_direction"] == "rising"
    assert row["independent_attention_direction"] == "rising"
    assert row["cross_source_alignment"] == "positive-signals-align"
    assert "combined_score" not in row


def test_market_outlook_flags_divergent_source_directions():
    result = build_market_outlook(
        niche_scans=[_scan("2026-12-20", 60), _scan("2026-11-20", 80)],
        trend_scans=[_trend("2026-12-21", 25.0, 30.0)],
    )
    assert result["candidates"][0]["cross_source_alignment"] == "signals-diverge"


def test_market_outlook_does_not_infer_direction_without_comparable_history():
    result = build_market_outlook(
        niche_scans=[_scan("2026-12-20", 60)],
        trend_scans=[_trend("2026-12-21", None, None)],
    )
    row = result["candidates"][0]
    assert result["status"] == "available"
    assert row["youtube_score_change_points"] is None
    assert row["independent_attention_direction"] == "unknown"
    assert row["cross_source_alignment"] == "insufficient-comparable-history"


def test_market_outlook_excludes_deep_dive_from_first_pass_comparison():
    deep = _scan("2026-12-22", 99, scan_type="deep-dive")
    result = build_market_outlook(
        niche_scans=[deep, _scan("2026-12-20", 60)],
        trend_scans=[_trend("2026-12-21", 0.0, None)],
    )
    assert result["niche_scan_id"] == "2026-12-20"
    assert result["candidates"][0]["previous_exploratory_score"] is None


def test_market_outlook_is_incomplete_when_one_source_is_missing():
    result = build_market_outlook(niche_scans=[_scan("2026-12-20", 60)], trend_scans=[])
    assert result["status"] == "incomplete"
    assert result["candidate_count"] == 1
    assert result["trend_scan_id"] is None
