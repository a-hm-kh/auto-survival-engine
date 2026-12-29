import pytest
from app.content_quality import audit_editorial_package


def _payload():
    return {
        "title": "A practical guide to safer home battery storage",
        "content_format": "long",
        "narration": ("Start with the basic safety question. A battery needs a suitable location. "
                      "Check the manufacturer instructions before installation. Keep the area clear "
                      "and use equipment rated for the system. Ask a qualified installer when unsure. "
                      "Never improvise electrical connections. Review local requirements before use. "
                      "These steps help you prepare better questions for a professional."),
        "sources": [{"id": "s1", "title": "Manufacturer safety guide",
                     "url": "https://example.com/safety"}],
        "claims": [{"statement": "Follow manufacturer instructions.",
                    "source_ids": ["s1"]}],
    }


def test_audit_passes_traceable_structure_but_never_claims_fact_check():
    result = audit_editorial_package(_payload())
    assert result["source_count"] == 1
    assert result["claim_count"] == 1
    assert result["checks"][-1]["status"] == "pass"
    assert any("not automated fact-checking" in item for item in result["limitations"])


def test_audit_blocks_invalid_source_urls_and_flags_missing_claim_sources():
    payload = _payload()
    payload["sources"][0]["url"] = "http://example.com"
    payload["claims"][0]["source_ids"] = ["missing"]
    result = audit_editorial_package(payload)
    assert result["status"] == "blocked"
    assert result["source_errors"]
    assert result["claim_errors"]


@pytest.mark.parametrize("field,value", [
    ("content_format", "reel"),
    ("title", ""),
    ("narration", ""),
])
def test_audit_rejects_invalid_required_inputs(field, value):
    payload = _payload()
    payload[field] = value
    with pytest.raises(ValueError):
        audit_editorial_package(payload)


def test_audit_rejects_oversized_source_and_claim_lists():
    payload = _payload()
    payload["sources"] = [{}] * 31
    with pytest.raises(ValueError):
        audit_editorial_package(payload)
