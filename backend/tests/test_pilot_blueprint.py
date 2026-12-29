from app.pilot_blueprint import build_pilot_blueprint
import pytest


def _scan():
    return {
        "id": "scan-1", "scan_type": "sub-niche", "niche_id": "ai-tools",
        "niche_name": "AI tools", "sub_niche_phrase": "AI workflow automation",
        "evidence": {"confidence": "medium"},
        "videos": [
            {"title": "AI workflow automation for beginners", "channel_id": "c1",
             "channel_title": "Alpha", "duration_seconds": 120, "views_per_day": 100},
            {"title": "AI workflow automation mistakes", "channel_id": "c2",
             "channel_title": "Beta", "duration_seconds": 600, "views_per_day": 80},
            {"title": "AI workflow automation tutorial", "channel_id": "c1",
             "channel_title": "Alpha", "duration_seconds": 90, "views_per_day": 60},
        ],
    }


def test_blueprint_uses_saved_scan_and_separates_format_length_evidence():
    result = build_pilot_blueprint(_scan())
    assert result["youtube_quota_used"] if "youtube_quota_used" in result else result["methodology"]["youtube_quota_used"] == 0
    assert result["sample"]["video_count"] == 3
    assert result["sample"]["distinct_channels"] == 2
    assert result["sample"]["median_views_per_day"] == 80
    assert result["sample"]["format_length_evidence"]["sampled_videos_under_or_equal_180_seconds"] == 2
    assert result["sample"]["format_length_evidence"]["sampled_videos_over_180_seconds"] == 1
    assert len(result["pilot_design"]["concepts"]) == 6
    assert result["status"] == "limited-sample"


def test_blueprint_rejects_non_subniche_and_empty_video_samples():
    with pytest.raises(ValueError):
        build_pilot_blueprint({"scan_type": "deep-dive"})
    with pytest.raises(ValueError):
        build_pilot_blueprint({"scan_type": "sub-niche", "sub_niche_phrase": "test", "videos": []})


def test_blueprint_includes_rights_and_claim_safety_checks():
    result = build_pilot_blueprint(_scan())
    assert any("rights" in item.lower() for item in result["risk_checks"])
    assert result["methodology"]["youtube_quota_used"] == 0
