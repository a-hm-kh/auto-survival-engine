from collections import Counter
from datetime import datetime, timedelta, timezone

import pytest

from app import database, niche_intelligence


def test_score_evidence_is_transparent_and_bounded():
    now = datetime.now(timezone.utc).isoformat()
    videos = [
        {"channel_id": "a", "views": 12000, "views_per_day": 120, "published_at": now},
        {"channel_id": "b", "views": 8000, "views_per_day": 80, "published_at": now},
        {"channel_id": "c", "views": 6000, "views_per_day": 60, "published_at": now},
        {"channel_id": "d", "views": 4000, "views_per_day": 40, "published_at": now},
        {"channel_id": "e", "views": 2000, "views_per_day": 20, "published_at": now},
    ]
    result = niche_intelligence.score_evidence(videos)
    assert 0 <= result["provisional_score"] <= 100
    assert result["confidence"] == "low"
    assert result["components"]["sample_size"] == 5
    assert result["components"]["recent_upload_share_90d"] == 100
    assert any("not a representative sample" in item for item in result["limitations"])


def test_score_evidence_handles_empty_sample():
    result = niche_intelligence.score_evidence([])
    assert result["provisional_score"] is None
    assert result["confidence"] == "none"


def test_discovery_requires_youtube_connection(monkeypatch):
    monkeypatch.setattr(niche_intelligence.youtube_integration, "_credentials", lambda: None)
    with pytest.raises(RuntimeError, match="Connect your YouTube account"):
        niche_intelligence.discover_niches()


def test_discovery_persists_all_candidate_results(monkeypatch, tmp_path):
    class Endpoint:
        def __init__(self, response):
            self.response = response

        def list(self, **kwargs):
            return self

        def execute(self):
            return self.response

    class FakeYoutube:
        def search(self):
            return Endpoint({"items": [{
                "id": {"videoId": "video-1"},
                "snippet": {
                    "title": "A practical tutorial",
                    "channelId": "channel-1",
                    "channelTitle": "Example channel",
                    "publishedAt": datetime.now(timezone.utc).isoformat(),
                },
            }]})

        def videos(self):
            return Endpoint({"items": [{
                "id": "video-1",
                "snippet": {"title": "A practical tutorial", "publishedAt": datetime.now(timezone.utc).isoformat()},
                "statistics": {"viewCount": "1000"},
            }]})

    monkeypatch.setattr(database, "DB_PATH", tmp_path / "niches.sqlite3")
    database.initialize_database()
    monkeypatch.setattr(niche_intelligence.youtube_integration, "_credentials", lambda: object())
    monkeypatch.setattr(niche_intelligence, "build", lambda *args, **kwargs: FakeYoutube())

    result = niche_intelligence.discover_niches(max_results=5)
    assert result["candidate_count"] == len(niche_intelligence.CANDIDATES)
    assert result["video_count"] == len(niche_intelligence.CANDIDATES)
    saved = database.fetch_niche_scans()
    assert len(saved) == 1
    assert saved[0]["id"] == result["id"]
    assert saved[0]["result"]["market"] == "global"


def test_discovery_rejects_out_of_range_result_count():
    with pytest.raises(ValueError, match="max_results"):
        niche_intelligence.discover_niches(max_results=4)



def test_score_evidence_accepts_naive_publication_timestamps():
    result = niche_intelligence.score_evidence([{
        "channel_id": "channel-1",
        "views": 500,
        "views_per_day": 10,
        "published_at": "2026-12-01T12:00:00",
    }])
    assert result["components"]["recent_upload_share_90d"] == 100



def test_deep_dive_rejects_unknown_niche():
    with pytest.raises(ValueError, match="Unknown niche"):
        niche_intelligence.deep_dive_niche("not-a-real-niche")


def test_deep_dive_uses_multiple_queries_and_deduplicates(monkeypatch, tmp_path):
    class Endpoint:
        def __init__(self, response):
            self.response = response

        def list(self, **kwargs):
            self.kwargs = kwargs
            return self

        def execute(self):
            return self.response

    class FakeYoutube:
        def __init__(self):
            self.search_calls = 0

        def search(self):
            self.search_calls += 1
            query = niche_intelligence.DEEP_DIVE_QUERIES["ai-tools"][self.search_calls - 1]
            return Endpoint({"items": [{
                "id": {"videoId": "shared-video"},
                "snippet": {
                    "title": "AI automation tools for creators",
                    "channelId": "channel-1",
                    "channelTitle": "Example channel",
                    "publishedAt": datetime.now(timezone.utc).isoformat(),
                },
            }]})

        def videos(self):
            return Endpoint({"items": [{
                "id": "shared-video",
                "snippet": {"title": "AI automation tools for creators", "publishedAt": datetime.now(timezone.utc).isoformat()},
                "statistics": {"viewCount": "2500"},
            }]})

    fake = FakeYoutube()
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "deep-dive.sqlite3")
    database.initialize_database()
    monkeypatch.setattr(niche_intelligence.youtube_integration, "_credentials", lambda: object())
    monkeypatch.setattr(niche_intelligence, "build", lambda *args, **kwargs: fake)

    result = niche_intelligence.deep_dive_niche("ai-tools", max_results=5)
    assert fake.search_calls == 5
    assert result["query_count"] == 5
    assert result["unique_video_count"] == 1
    assert len(result["videos"][0]["matched_queries"]) == 5
    assert database.fetch_niche_scans()[0]["result"]["scan_type"] == "deep-dive"



def test_sub_niche_research_runs_five_variants_and_saves_result(monkeypatch, tmp_path):
    class Endpoint:
        def __init__(self, response):
            self.response = response

        def list(self, **kwargs):
            return self

        def execute(self):
            return self.response

    class FakeYoutube:
        def __init__(self):
            self.search_calls = 0

        def search(self):
            self.search_calls += 1
            return Endpoint({"items": [{
                "id": {"videoId": "sub-video"},
                "snippet": {
                    "title": "Budget planner tips for beginners",
                    "channelId": "channel-a",
                    "channelTitle": "Budget Channel",
                    "publishedAt": datetime.now(timezone.utc).isoformat(),
                },
            }]})

        def videos(self):
            return Endpoint({"items": [{
                "id": "sub-video",
                "snippet": {"title": "Budget planner tips for beginners", "publishedAt": datetime.now(timezone.utc).isoformat()},
                "statistics": {"viewCount": "1800"},
                "contentDetails": {"duration": "PT4M"},
            }]})

    fake = FakeYoutube()
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "sub-niche.sqlite3")
    database.initialize_database()
    monkeypatch.setattr(niche_intelligence.youtube_integration, "_credentials", lambda: object())
    monkeypatch.setattr(niche_intelligence, "build", lambda *args, **kwargs: fake)

    result = niche_intelligence.research_subniche("personal-finance", "  budget   planner ")
    assert fake.search_calls == 5
    assert result["sub_niche_phrase"] == "budget planner"
    assert result["unique_video_count"] == 1
    assert len(result["query_results"]) == 5
    assert len(result["videos"][0]["matched_queries"]) == 5
    assert database.fetch_niche_scans()[0]["result"]["scan_type"] == "sub-niche"


@pytest.mark.parametrize("phrase", ["", "ab", "x" * 61, "one two three four five six seven eight nine"])
def test_sub_niche_research_rejects_invalid_phrase(phrase):
    with pytest.raises(ValueError, match="phrase"):
        niche_intelligence.research_subniche("personal-finance", phrase)



def test_deep_dive_requires_youtube_connection(monkeypatch):
    monkeypatch.setattr(niche_intelligence.youtube_integration, "_credentials", lambda: None)
    with pytest.raises(RuntimeError, match="Connect your YouTube account"):
        niche_intelligence.deep_dive_niche("ai-tools")



@pytest.mark.parametrize(
    ("raw", "expected"),
    [("PT59S", 59), ("PT3M", 180), ("PT1H2M3S", 3723), ("PT0S", 0), ("", None), ("P1D", None)],
)
def test_parse_iso_video_duration(raw, expected):
    assert niche_intelligence._parse_duration(raw) == expected



def test_format_sample_summary_separates_length_buckets_without_claiming_format():
    videos = [
        {"duration_seconds": 45, "views_per_day": 100, "views": 1000, "channel_id": "a"},
        {"duration_seconds": 120, "views_per_day": 200, "views": 2000, "channel_id": "b"},
        {"duration_seconds": 600, "views_per_day": 300, "views": 3000, "channel_id": "b"},
        {"duration_seconds": None, "views_per_day": 50, "views": 500, "channel_id": "c"},
    ]
    result = niche_intelligence._format_sample_summary(videos)
    assert result["videos_with_duration"] == 3
    assert result["duration_unknown"] == 1
    assert result["duration_buckets"]["short_under_60s"]["video_count"] == 1
    assert result["duration_buckets"]["short_61_to_180s"]["video_count"] == 1
    assert result["duration_buckets"]["longer_than_180s"]["video_count"] == 1
    assert result["all_sample"]["median_views_per_day"] == 150
    assert "not authoritative" in result["warning"]


def test_percentile_interpolates_and_handles_empty_values():
    assert niche_intelligence._percentile([10, 20, 30, 40], 0.75) == 32.5
    assert niche_intelligence._percentile([], 0.9) is None



def test_topic_clusters_require_multiple_videos_and_rank_observed_terms():
    videos = [
        {"title": "AI automation for small business", "channel_id": "a", "views": 1000, "views_per_day": 100},
        {"title": "AI automation tools for creators", "channel_id": "b", "views": 2000, "views_per_day": 200},
        {"title": "AI agents and automation workflow", "channel_id": "c", "views": 1500, "views_per_day": 150},
        {"title": "One-off topic", "channel_id": "d", "views": 10, "views_per_day": 1},
    ]
    clusters = niche_intelligence._build_topic_clusters(videos, Counter({"automation": 3, "business": 1}))
    automation = next(item for item in clusters if item["term"] == "automation")
    assert automation["video_count"] == 3
    assert automation["distinct_channels"] == 3
    assert automation["median_views_per_day"] == 150
    assert all(item["term"] != "business" for item in clusters)

    
def test_topic_clusters_extract_recurring_multiword_phrases():
    videos = [
        {"title": "Budget planner for beginners", "channel_id": "a", "views": 1000, "views_per_day": 100},
        {"title": "Best budget planner apps", "channel_id": "b", "views": 2000, "views_per_day": 200},
        {"title": "How to use a budget planner", "channel_id": "c", "views": 1500, "views_per_day": 150},
        {"title": "Saving money every month", "channel_id": "d", "views": 500, "views_per_day": 50},
    ]
    clusters = niche_intelligence._build_topic_clusters(videos, Counter({"budget": 3, "planner": 3, "saving": 1}))
    phrase = next(item for item in clusters if item["term"] == "budget planner")
    assert phrase["pattern_type"] == "phrase"
    assert phrase["video_count"] == 3
    assert phrase["distinct_channels"] == 3
    assert phrase["median_views_per_day"] == 150


def test_score_confidence_is_high_only_with_broad_well_covered_sample():
    published = datetime.now(timezone.utc).isoformat()
    videos = [
        {"views": 1000 + index, "views_per_day": 100 + index, "channel_id": f"channel-{index % 12}", "published_at": published}
        for index in range(40)
    ]
    result = niche_intelligence.score_evidence(videos)
    assert result["confidence"] == "high"
    assert result["sample_quality"]["sample_size"] == 40
    assert result["sample_quality"]["distinct_channels"] == 12


def test_score_confidence_stays_low_when_many_results_come_from_one_channel():
    published = datetime.now(timezone.utc).isoformat()
    videos = [
        {"views": 1000 + index, "views_per_day": 100 + index, "channel_id": "same-channel", "published_at": published}
        for index in range(40)
    ]
    result = niche_intelligence.score_evidence(videos)
    assert result["confidence"] == "low"
    assert result["sample_quality"]["distinct_channels"] == 1

def test_commercial_intent_signals_separate_disclosures_from_offer_language():
    videos = [
        {
            "title": "Best budget planner review",
            "description": "This video is sponsored. Use code SAVE10 for a discount.",
        },
        {
            "title": "Free spreadsheet tutorial",
            "description": "Download the template and compare the tools.",
        },
        {"title": "How to plan your week", "description": ""},
    ]
    result = niche_intelligence.commercial_intent_signals(videos)
    assert result["sample_size"] == 3
    assert result["videos_with_description"] == 2
    assert result["disclosure_marker_video_counts"]["sponsorship"] == 1
    assert result["disclosure_marker_video_counts"]["discount_code"] == 1
    assert result["commercial_language_video_counts"]["review_or_comparison"] == 2
    assert result["commercial_language_video_counts"]["product_or_service"] == 1
    assert "not verified sponsorships" in result["warning"]


def test_commercial_intent_signals_return_unknown_percentages_for_empty_sample():
    result = niche_intelligence.commercial_intent_signals([])
    assert result["sample_size"] == 0
    assert result["disclosure_marker_share_percent"]["sponsorship"] is None


def test_production_feasibility_reports_recent_supply_and_channel_concentration():
    now = datetime.now(timezone.utc)
    videos = [
        {
            "published_at": (now - timedelta(days=days)).isoformat(),
            "channel_id": channel,
            "description": "Useful description",
            "duration_seconds": 120,
        }
        for days, channel in [(5, "a"), (20, "a"), (45, "b"), (100, "c"), (160, "d"), (250, "e")]
    ]
    result = niche_intelligence.production_feasibility_signals(videos)
    assert result["sample_size"] == 6
    assert result["dated_video_count"] == 6
    assert result["videos_published_last_90_days"] == 3
    assert result["videos_published_last_180_days"] == 5
    assert result["active_publication_months_last_180_days"] >= 1
    assert result["distinct_channels"] == 5
    assert result["top_three_channel_sample_share_percent"] == 66.7
    assert result["description_coverage_percent"] == 100
    assert "cannot establish total topic supply" in result["interpretation"]


def test_production_feasibility_handles_empty_and_undated_samples():
    result = niche_intelligence.production_feasibility_signals([
        {"published_at": "not-a-date", "channel_id": "one"}
    ])
    assert result["dated_video_count"] == 0
    assert result["date_coverage_percent"] == 0
    assert result["videos_published_last_90_days"] == 0
    assert result["top_three_channel_sample_share_percent"] == 100
    empty = niche_intelligence.production_feasibility_signals([])
    assert empty["date_coverage_percent"] is None
    assert empty["top_three_channel_sample_share_percent"] is None


def test_competitor_and_gap_signals_rank_channels_and_flag_only_limited_high_performance_topics():
    videos = [
        {"channel_id": "a", "channel_title": "Alpha", "title": "Budget planner basics", "views": 5000, "views_per_day": 500},
        {"channel_id": "a", "channel_title": "Alpha", "title": "Budget planner tips", "views": 4000, "views_per_day": 400},
        {"channel_id": "b", "channel_title": "Beta", "title": "Budget planner guide", "views": 3000, "views_per_day": 300},
        {"channel_id": "c", "channel_title": "Gamma", "title": "Saving money", "views": 100, "views_per_day": 10},
        {"channel_id": "d", "channel_title": "Delta", "title": "Saving money tips", "views": 120, "views_per_day": 12},
    ]
    clusters = [
        {"term": "budget planner", "pattern_type": "phrase", "video_count": 3, "distinct_channels": 2, "median_views_per_day": 400},
        {"term": "saving money", "pattern_type": "phrase", "video_count": 2, "distinct_channels": 2, "median_views_per_day": 11},
    ]
    result = niche_intelligence.competitor_and_gap_signals(videos, clusters)
    assert result["competitors"][0]["channel_title"] == "Alpha"
    assert result["competitor_channel_count"] == 4
    assert [item["term"] for item in result["observed_content_opportunities"]] == ["budget planner"]
    assert "not proof of an unmet market need" in result["warning"]


def test_competitor_and_gap_signals_do_not_invent_opportunities_for_empty_sample():
    result = niche_intelligence.competitor_and_gap_signals([], [])
    assert result["competitors"] == []
    assert result["observed_content_opportunities"] == []
    assert result["sample_median_views_per_day"] is None


def test_opportunity_assessment_combines_available_proxies_and_renormalizes_weights():
    videos = [
        {"channel_id": "a", "published_at": "2026-12-01T00:00:00Z", "views_per_day": 100},
        {"channel_id": "b", "published_at": "2026-11-01T00:00:00Z", "views_per_day": 80},
        {"channel_id": "c", "published_at": "2026-10-01T00:00:00Z", "views_per_day": 60},
        {"channel_id": "d", "published_at": "2026-09-01T00:00:00Z", "views_per_day": 40},
        {"channel_id": "e", "published_at": "2026-08-01T00:00:00Z", "views_per_day": 20},
    ]
    evidence = {"components": {"public_demand_signal": 70, "competitive_opportunity_signal": 60}}
    commercial = {"commercial_language_share_percent": {"pricing_or_cost": 40, "review_or_comparison": 20, "product_or_service": 60, "purchase_action": 20}}
    production = {"active_publication_months_last_180_days": 4, "videos_published_last_180_days": 10, "distinct_channels": 5}
    result = niche_intelligence.opportunity_assessment(videos, evidence, commercial, production)
    assert result["exploratory_score"] is not None
    assert result["status"] == "exploratory-only"
    assert result["component_count"] == 4
    assert result["available_weight_percent"] == 80
    assert "observed_topic_opportunity_proxy" in result["missing_components"]
    assert "not a forecast" in result["interpretation"]


def test_opportunity_assessment_withholds_score_when_required_evidence_is_missing():
    result = niche_intelligence.opportunity_assessment(
        [{"channel_id": "a"}] * 5,
        {"components": {"public_demand_signal": 50}},
        {"commercial_language_share_percent": {}},
        {"active_publication_months_last_180_days": 0, "videos_published_last_180_days": 0, "distinct_channels": 1},
    )
    assert result["exploratory_score"] is None
    assert result["status"] == "insufficient-evidence"
    assert "competitive_opportunity_proxy" in result["missing_components"]


def test_opportunity_assessment_topic_component_is_zero_when_no_qualifying_topic_is_observed():
    result = niche_intelligence.opportunity_assessment(
        [{"channel_id": str(i)} for i in range(6)],
        {"components": {"public_demand_signal": 60, "competitive_opportunity_signal": 50}},
        {"commercial_language_share_percent": {"pricing_or_cost": 10}},
        {"active_publication_months_last_180_days": 3, "videos_published_last_180_days": 6, "distinct_channels": 6},
        {"sample_median_views_per_day": 100, "observed_content_opportunities": []},
    )
    assert result["components"]["observed_topic_opportunity_proxy"]["score"] == 0


def test_apply_scan_consistency_uses_prior_first_pass_runs_and_penalizes_variation():
    candidates = [
        {"id": "ai-tools", "opportunity_assessment": {"exploratory_score": 80}},
        {"id": "pets", "opportunity_assessment": {"exploratory_score": 70}},
    ]
    previous = [
        {"result": {"scan_type": "first-pass", "candidates": [
            {"id": "ai-tools", "opportunity_assessment": {"exploratory_score": 82}},
            {"id": "pets", "opportunity_assessment": {"exploratory_score": 71}},
        ]}},
        {"result": {"candidates": [
            {"id": "ai-tools", "opportunity_assessment": {"exploratory_score": 20}},
            {"id": "pets", "opportunity_assessment": {"exploratory_score": 69}},
        ]}},
        {"result": {"scan_type": "deep-dive", "candidates": [
            {"id": "ai-tools", "opportunity_assessment": {"exploratory_score": 99}},
        ]}},
    ]
    niche_intelligence.apply_scan_consistency(candidates, previous)
    assert candidates[0]["scan_consistency"]["observations"] == 3
    assert candidates[0]["scan_consistency"]["repeatability"] == "variable-across-observed-scans"
    assert candidates[1]["scan_consistency"]["repeatability"] == "variable-across-observed-scans"
    assert candidates[0]["scan_consistency"]["ranking_score"] < 80


def test_apply_scan_consistency_withholds_repeatability_claim_with_one_observation():
    candidates = [{"id": "science", "opportunity_assessment": {"exploratory_score": 55}}]
    niche_intelligence.apply_scan_consistency(candidates, [])
    assert candidates[0]["scan_consistency"]["observations"] == 1
    assert candidates[0]["scan_consistency"]["repeatability"] == "insufficient-repeat-scans"
    assert candidates[0]["scan_consistency"]["ranking_score"] == 55


def test_apply_scan_consistency_ignores_missing_scores_and_non_first_pass_history():
    candidates = [{"id": "history", "opportunity_assessment": {"exploratory_score": 60}}]
    previous = [
        {"result": {"scan_type": "deep-dive", "candidates": [
            {"id": "history", "opportunity_assessment": {"exploratory_score": 95}},
        ]}},
        {"result": {"candidates": [
            {"id": "history", "opportunity_assessment": {"exploratory_score": None}},
        ]}},
    ]
    niche_intelligence.apply_scan_consistency(candidates, previous)
    assert candidates[0]["scan_consistency"]["observations"] == 1
    assert candidates[0]["scan_consistency"]["ranking_score"] == 60
