import pytest

from app import story_generation


@pytest.mark.asyncio
async def test_story_batch_includes_learning_brief_only_when_explicitly_enabled(monkeypatch):
    bible = {
        "setting": "Winter forest",
        "protagonist": "A consistent stick figure",
        "survival_rules": "Track food and water",
        "tone_and_style": "Grounded cinematic second person",
        "continuity_notes": "",
    }
    monkeypatch.setattr(story_generation.database, "fetch_story_bible", lambda project_id: bible)
    monkeypatch.setattr(story_generation.database, "fetch_story_days", lambda project_id: [])
    monkeypatch.setattr(story_generation.database, "save_story_day", lambda *args, **kwargs: {})
    monkeypatch.setattr(story_generation.database, "save_story_bible", lambda *args, **kwargs: {})
    learning = {"actions": [{"source": "own_channel_views", "recommendation": "Test stronger opening hooks."}]}
    monkeypatch.setattr(story_generation, "build_learning_brief", lambda: learning)
    captured = {}

    async def fake_chat_json(messages):
        import json
        captured.update(json.loads(messages[1]["content"]))
        return {
            "days": [
                {"day_number": number, "title": f"Day {number}",
                 "narration": "You move through the frozen forest and carefully protect your limited supplies. " * 2,
                 "visual_prompts": ["Cinematic wide shot", "Close detail"]}
                for number in range(1, 11)
            ],
            "continuity_update": "The water supply remains limited.",
        }

    monkeypatch.setattr(story_generation, "chat_json", fake_chat_json)
    job = {"payload": {"project_id": "project-1", "batch_number": 1, "use_learning_brief": True}}
    await story_generation.generate_story_batch(job, lambda progress: None, lambda: False)
    assert captured["learning_brief"] == learning
    assert len(captured["days_to_generate"]) == 10


@pytest.mark.asyncio
async def test_story_batch_does_not_load_learning_brief_by_default(monkeypatch):
    bible = {"setting": "Forest", "protagonist": "Stick figure", "survival_rules": "", "tone_and_style": "", "continuity_notes": ""}
    monkeypatch.setattr(story_generation.database, "fetch_story_bible", lambda project_id: bible)
    monkeypatch.setattr(story_generation.database, "fetch_story_days", lambda project_id: [])
    monkeypatch.setattr(story_generation.database, "save_story_day", lambda *args, **kwargs: {})
    monkeypatch.setattr(story_generation, "build_learning_brief", lambda: (_ for _ in ()).throw(AssertionError("must not load")))
    captured = {}

    async def fake_chat_json(messages):
        import json
        captured.update(json.loads(messages[1]["content"]))
        return {
            "days": [
                {"day_number": number, "title": f"Day {number}",
                 "narration": "You move through the frozen forest and carefully protect your limited supplies. " * 2,
                 "visual_prompts": ["Cinematic wide shot", "Close detail"]}
                for number in range(1, 11)
            ]
        }

    monkeypatch.setattr(story_generation, "chat_json", fake_chat_json)
    await story_generation.generate_story_batch(
        {"payload": {"project_id": "project-1", "batch_number": 1}},
        lambda progress: None, lambda: False,
    )
    assert captured["learning_brief"] is None
