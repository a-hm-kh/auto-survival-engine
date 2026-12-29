from app.decision_brief import build_decision_brief


def _candidate(niche_id="ai-tools", score=72, confidence="high", channels=12):
    return {
        "id": niche_id,
        "name": "AI tools",
        "video_count": 20,
        "evidence": {
            "confidence": confidence,
            "sample_quality": {"distinct_channels": channels},
        },
        "opportunity_assessment": {"exploratory_score": score},
    }


def _scan(result, created_at="2026-01-01T00:00:00+00:00"):
    return {"created_at": created_at, "result": result}


def test_decision_brief_advances_strong_first_pass_to_deep_dive():
    result = build_decision_brief(
        [_scan({"scan_type": "first-pass", "candidates": [_candidate()]})],
        [],
    )
    row = result["candidates"][0]
    assert row["status"] == "deep-dive-recommended"
    assert row["deep_dive_confidence"] == "not-run"
    assert any("No saved five-query deep dive" in item for item in row["evidence_gaps"])
    assert result["youtube_quota_used"] == 0


def test_decision_brief_advances_deep_dive_to_subniche_tests():
    candidate = _candidate()
    deep = {
        "scan_type": "deep-dive",
        "niche_id": "ai-tools",
        "unique_video_count": 30,
        "evidence": {"confidence": "medium"},
        "opportunity_assessment": {"exploratory_score": 66},
    }
    result = build_decision_brief(
        [_scan({"scan_type": "first-pass", "candidates": [candidate]}) , _scan(deep, "2026-01-02T00:00:00+00:00")],
        [],
    )
    row = result["candidates"][0]
    assert row["status"] == "test-subniches"
    assert row["deep_dive_video_count"] == 30
    assert any("No independently formulated sub-niche" in item for item in row["evidence_gaps"])


def test_decision_brief_moves_subniche_to_production_validation_not_auto_approval():
    candidate = _candidate()
    sub = {
        "scan_type": "sub-niche",
        "niche_id": "ai-tools",
        "sub_niche_phrase": "AI workflow automation",
        "unique_video_count": 24,
        "evidence": {"confidence": "medium"},
        "opportunity_assessment": {"exploratory_score": 61},
    }
    result = build_decision_brief(
        [_scan({"scan_type": "first-pass", "candidates": [candidate]}), _scan(sub, "2026-01-03T00:00:00+00:00")],
        [],
    )
    row = result["candidates"][0]
    assert row["status"] == "production-validation-next"
    assert "pilot" in row["next_action"]
    assert result["methodology"]["rule"].startswith("This is a research queue")


def test_decision_brief_keeps_weak_or_missing_data_as_evidence_gap():
    candidate = _candidate(score=22, confidence="low", channels=2)
    result = build_decision_brief(
        [_scan({"scan_type": "first-pass", "candidates": [candidate]})],
        [],
    )
    row = result["candidates"][0]
    assert row["status"] == "collect-more-evidence"
    assert row["first_pass_score"] == 22
    assert row["evidence_gaps"]
    assert "permanently" not in row["next_action"]


def test_decision_brief_is_incomplete_without_first_pass_scan():
    result = build_decision_brief([], [])
    assert result["status"] == "incomplete"
    assert result["candidate_count"] == 0
    assert result["candidates"] == []
