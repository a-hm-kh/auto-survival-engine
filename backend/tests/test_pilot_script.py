import json
import pytest
from app import pilot_script


@pytest.mark.asyncio
async def test_generate_pilot_script_saves_validated_draft(monkeypatch, tmp_path):
    project = "12345678-1234-5678-1234-567812345678"
    monkeypatch.setattr(pilot_script, "_project_dir", lambda _: tmp_path)
    async def fake_chat(messages):
        return {
            "title": "A useful practical guide for beginners",
            "narration": " ".join(["Clear useful narration"] * 45),
            "visual_beats": [f"Original visual beat {i}" for i in range(6)],
            "claims": [{"statement": "A claim from source.", "source_ids": ["s1"]}],
            "description": "A careful guide.", "hashtags": ["#guide"],
        }
    monkeypatch.setattr(pilot_script, "chat_json", fake_chat)
    progress = []
    await pilot_script.generate_pilot_script(
        {"payload": {"project_id": project, "niche": "Home DIY", "angle": "Beginner mistakes",
                    "audience": "English-speaking beginners", "content_format": "short",
                    "sources": [{"id": "s1", "url": "https://example.com"}]}},
        progress.append, lambda: False)
    saved = json.loads((tmp_path / "pilot-script.json").read_text(encoding="utf-8"))
    assert saved["word_count"] == 135
    assert saved["claims"][0]["source_ids"] == ["s1"]
    assert saved["status"] == "draft-needs-human-review"
    assert progress[-1] == 95


@pytest.mark.asyncio
async def test_generate_pilot_script_rejects_unknown_source_ids(monkeypatch, tmp_path):
    monkeypatch.setattr(pilot_script, "_project_dir", lambda _: tmp_path)
    async def fake_chat(messages):
        return {"title": "A useful practical guide for beginners",
                "narration": " ".join(["Clear useful narration"] * 45),
                "visual_beats": [f"Beat {i}" for i in range(6)],
                "claims": [{"statement": "Claim", "source_ids": ["unknown"]}]}
    monkeypatch.setattr(pilot_script, "chat_json", fake_chat)
    with pytest.raises(pilot_script.PilotScriptError, match="unknown source ID"):
        await pilot_script.generate_pilot_script(
            {"payload": {"project_id": "12345678-1234-5678-1234-567812345678",
                         "niche": "DIY", "angle": "Mistakes", "audience": "Beginners",
                         "content_format": "short", "sources": [{"id": "s1"}]}},
            lambda _: None, lambda: False)


def test_read_pilot_script_returns_none_when_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(pilot_script, "_project_dir", lambda _: tmp_path)
    assert pilot_script.read_pilot_script("12345678-1234-5678-1234-567812345678") is None
