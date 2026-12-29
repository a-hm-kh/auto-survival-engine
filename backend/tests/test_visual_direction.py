import pytest

from app.visual_direction import build_visual_direction


def test_visual_direction_assigns_distinct_shot_language_to_scene_types():
    result = build_visual_direction([
        "A heavy rain storm approaches the campsite.",
        "A survivor lights a campfire beside the shelter.",
        "The person repairs a damaged rope with a practical tool.",
        "A river flows through a forest valley.",
        "A vehicle travels along a mountain road.",
    ], "Wilderness skills")
    scenes = result["scenes"]
    assert [scene["scene_type"] for scene in scenes] == [
        "weather", "fire", "person", "water", "vehicle"
    ]
    assert len({scene["shot_framing"] for scene in scenes}) >= 4
    assert all(scene["prompt"] and scene["composition"] for scene in scenes)


def test_visual_direction_is_deterministic_and_preserves_scene_order():
    beats = [
        "Wide forest landscape at dawn.",
        "Close-up of hands preparing food.",
        "A river flows through a forest valley.",
        "A tent stands in the wind.",
        "A tool is used to repair the shelter.",
    ]
    first = build_visual_direction(beats, "Field guide")
    second = build_visual_direction(beats, "Field guide")
    assert first == second
    assert [scene["description"] for scene in first["scenes"]] == beats
    assert [scene["scene_index"] for scene in first["scenes"]] == [1, 2, 3, 4, 5]


@pytest.mark.parametrize("beats", [[], ["one"], ["a", "b", "c", "d"]])
def test_visual_direction_rejects_too_few_scenes(beats):
    with pytest.raises(ValueError, match="5-10"):
        build_visual_direction(beats)


def test_visual_direction_rejects_blank_scene_description():
    with pytest.raises(ValueError, match="non-empty"):
        build_visual_direction(["one", "two", "three", "four", " ", "six"])
