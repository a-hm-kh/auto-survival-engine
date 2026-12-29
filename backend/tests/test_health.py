import pytest
from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr("app.database.DB_PATH", tmp_path / "engine-test.sqlite3")
    with TestClient(app) as test_client:
        yield test_client


def test_health_endpoint_returns_ok(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_dashboard_returns_unconnected_channel_state(client: TestClient) -> None:
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    assert response.json()["channel_connected"] is False
    assert response.json()["analytics_available"] is False


def test_automation_pause_state_can_be_changed(client: TestClient) -> None:
    paused = client.post("/api/automation/pause", json={"paused": True})
    assert paused.status_code == 200
    assert paused.json()["paused"] is True
    blocked = client.post("/api/jobs", json={"kind": "script", "title": "Test script"})
    assert blocked.status_code == 409
    resumed = client.post("/api/automation/pause", json={"paused": False})
    assert resumed.status_code == 200
    assert resumed.json()["paused"] is False


def test_projects_and_jobs_are_persisted(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "100 Days Survival", "format": "series"})
    assert project.status_code == 201
    assert project.json()["status"] == "idea"
    assert client.get("/api/projects").json()["total"] == 1
    job = client.post("/api/jobs", json={"kind": "script", "title": "Write day one"})
    assert job.status_code == 201
    assert job.json()["status"] == "queued"
    changed = client.post(
        f"/api/jobs/{job.json()['id']}/status",
        json={"status": "completed", "progress": 100},
    )
    assert changed.status_code == 200
    assert changed.json()["progress"] == 100
    assert client.get("/api/jobs").json()["total"] == 1


def test_invalid_project_format_is_rejected(client: TestClient) -> None:
    response = client.post("/api/projects", json={"title": "Bad format", "format": "movie"})
    assert response.status_code == 422


def test_cancel_and_retry_job(client: TestClient) -> None:
    created = client.post("/api/jobs", json={"kind": "script", "title": "Retry me"}).json()
    cancelled = client.post(f"/api/jobs/{created['id']}/cancel")
    assert cancelled.status_code == 200
    assert cancelled.json()["status"] == "cancelled"
    retried = client.post(f"/api/jobs/{created['id']}/retry")
    assert retried.status_code == 200
    assert retried.json()["status"] == "queued"
    assert retried.json()["progress"] == 0


def test_running_jobs_are_recovered_after_restart(tmp_path, monkeypatch) -> None:
    from app import database
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "recovery.sqlite3")
    database.initialize_database()
    database.create_job("script", "Interrupted script")
    with database.connect() as connection:
        connection.execute("UPDATE jobs SET status='running'")
    database.initialize_database()
    job = database.fetch_jobs()[0]
    assert job["status"] == "queued"
    assert "restart" in job["error_message"]



def test_story_bible_is_saved_and_updated(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "Survival series", "format": "series"}).json()
    url = f"/api/projects/{project['id']}/story-bible"
    saved = client.put(url, json={
        "setting": "Abandoned northern town",
        "protagonist": "A resourceful lone survivor",
        "survival_rules": "Track food, water, warmth and injuries",
        "tone_and_style": "Grounded cinematic second person",
        "continuity_notes": "The radio signal remains unexplained",
    })
    assert saved.status_code == 200
    assert saved.json()["setting"] == "Abandoned northern town"
    assert client.get(url).json()["continuity_notes"] == "The radio signal remains unexplained"


def test_story_days_are_saved_in_ten_day_batches_and_upserted(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "100 days", "format": "series"}).json()
    url = f"/api/projects/{project['id']}/story-days/21"
    payload = {
        "title": "The frozen signal",
        "narration": "You find a weak radio signal.",
        "visual_prompts": ["Wide shot of a frozen road", "Close-up of a damaged radio"],
        "status": "review",
    }
    first = client.put(url, json=payload)
    assert first.status_code == 200
    assert first.json()["batch_number"] == 3
    assert first.json()["visual_prompts"] == payload["visual_prompts"]
    payload["title"] = "The signal returns"
    second = client.put(url, json=payload)
    assert second.status_code == 200
    assert second.json()["title"] == "The signal returns"
    listing = client.get(f"/api/projects/{project['id']}/story-days?batch=3")
    assert listing.json()["total"] == 1


def test_story_day_rejects_out_of_range_day(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "100 days", "format": "series"}).json()
    response = client.put(f"/api/projects/{project['id']}/story-days/101", json={})
    assert response.status_code == 422


@pytest.mark.asyncio
async def test_worker_claims_and_completes_only_supported_jobs(tmp_path, monkeypatch) -> None:
    from app import database
    from app.worker import JobWorker
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "worker.sqlite3")
    database.initialize_database()
    queued = database.create_job("script", "Create first script")

    async def script_handler(job, report_progress, cancelled):
        assert job["id"] == queued["id"]
        assert not cancelled()
        report_progress(55)

    worker = JobWorker(handlers={"script": script_handler})
    assert await worker.run_once() is True
    saved = database.fetch_jobs()[0]
    assert saved["status"] == "completed"
    assert saved["progress"] == 100
    assert saved["attempts"] == 1


@pytest.mark.asyncio
async def test_worker_does_not_claim_jobs_without_handlers_or_when_paused(tmp_path, monkeypatch) -> None:
    from app import database
    from app.worker import JobWorker
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "worker-pause.sqlite3")
    database.initialize_database()
    database.create_job("script", "Keep queued")
    worker = JobWorker(handlers={})
    assert await worker.run_once() is False
    database.set_setting("automation_paused", "true")
    worker = JobWorker(handlers={"script": lambda *_: None})
    assert await worker.run_once() is False
    assert database.fetch_jobs()[0]["status"] == "queued"


@pytest.mark.asyncio
async def test_worker_records_handler_errors_as_failed(tmp_path, monkeypatch) -> None:
    from app import database
    from app.worker import JobWorker
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "worker-error.sqlite3")
    database.initialize_database()
    database.create_job("script", "Fail clearly")

    async def broken_handler(*_args):
        raise RuntimeError("Provider is not configured")

    worker = JobWorker(handlers={"script": broken_handler})
    assert await worker.run_once() is True
    saved = database.fetch_jobs()[0]
    assert saved["status"] == "failed"
    assert "Provider is not configured" in saved["error_message"]


@pytest.mark.asyncio
async def test_story_generator_saves_each_day_incrementally(tmp_path, monkeypatch) -> None:
    from app import database, story_generation
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "story-generator.sqlite3")
    database.initialize_database()
    project = database.create_project("Survival 100", "series")
    database.save_story_bible(project["id"], {
        "setting": "Remote winter forest",
        "protagonist": "One lone adult survivor",
        "survival_rules": "Track food, water, warmth and injuries",
        "tone_and_style": "Grounded cinematic second person",
        "continuity_notes": "A distant radio signal repeats nightly.",
    })

    async def fake_chat_json(messages):
        import json
        prompt = json.loads(messages[1]["content"])
        requested = prompt["days_to_generate"]
        return {
            "days": [
                {
                    "day_number": number,
                    "title": f"Day {number}",
                    "narration": ("You follow the frozen creek and ration your food carefully. " * 5),
                    "visual_prompts": ["Wide cinematic forest shot", "Close-up of frosted supplies"],
                }
                for number in requested
            ],
            "continuity_update": "The radio signal grows clearer.",
        }

    monkeypatch.setattr(story_generation, "chat_json", fake_chat_json)
    progress = []
    await story_generation.generate_story_batch(
        {"payload": {"project_id": project["id"], "batch_number": 1}},
        progress.append,
        lambda: False,
    )
    saved = database.fetch_story_days(project["id"], batch_number=1)
    assert len(saved) == 10
    assert saved[0]["status"] == "review"
    assert saved[-1]["day_number"] == 10
    assert progress[-1] == 95
    bible = database.fetch_story_bible(project["id"])
    assert "radio signal grows clearer" in bible["continuity_notes"]


@pytest.mark.asyncio
async def test_story_generator_resumes_only_missing_days(tmp_path, monkeypatch) -> None:
    from app import database, story_generation
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "story-resume.sqlite3")
    database.initialize_database()
    project = database.create_project("Survival resume", "series")
    database.save_story_bible(project["id"], {"setting": "Forest"})
    database.save_story_day(project["id"], 1, "Existing day", "Existing narration", ["Prompt"])
    requested_days = []

    async def fake_chat_json(messages):
        import json
        prompt = json.loads(messages[1]["content"])
        requested_days.extend(prompt["days_to_generate"])
        return {
            "days": [
                {
                    "day_number": number,
                    "title": f"Day {number}",
                    "narration": ("You make a careful decision and conserve your supplies. " * 5),
                    "visual_prompts": ["Wide shot", "Close-up"],
                }
                for number in prompt["days_to_generate"]
            ]
        }

    monkeypatch.setattr(story_generation, "chat_json", fake_chat_json)
    await story_generation.generate_story_batch(
        {"payload": {"project_id": project["id"], "batch_number": 1}},
        lambda _: None,
        lambda: False,
    )
    assert requested_days == list(range(2, 11))
    assert len(database.fetch_story_days(project["id"], batch_number=1)) == 10


@pytest.mark.asyncio
async def test_voiceover_generates_audio_only_for_approved_batch(tmp_path, monkeypatch) -> None:
    from app import database, voiceover
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "voiceover.sqlite3")
    monkeypatch.setattr(voiceover, "_output_dir", lambda project_id, batch: tmp_path / "voice")
    database.initialize_database()
    project = database.create_project("Voice test", "series")
    for number in range(1, 11):
        database.save_story_day(
            project["id"], number, f"Day {number}",
            "You move carefully through the cold and protect your supplies. " * 4,
            ["Wide shot", "Close-up"], status="approved",
        )

    class FakeCommunicate:
        def __init__(self, text, voice, rate, pitch):
            assert voice == "en-US-GuyNeural"
            self.text = text

        async def save(self, path):
            from pathlib import Path
            Path(path).write_bytes(b"fake-mp3")

    monkeypatch.setattr(voiceover.edge_tts, "Communicate", FakeCommunicate)
    progress = []
    await voiceover.generate_voiceover_batch(
        {"payload": {"project_id": project["id"], "batch_number": 1}},
        progress.append,
        lambda: False,
    )
    output = tmp_path / "voice"
    assert (output / "day-001.mp3").read_bytes() == b"fake-mp3"
    import json
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["items"]) == 10
    assert progress[-1] == 95


def test_voiceover_queue_requires_all_days_approved(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "Voice gate", "format": "series"}).json()
    for number in range(1, 11):
        client.put(
            f"/api/projects/{project['id']}/story-days/{number}",
            json={"title": f"Day {number}", "narration": "Narration " * 20,
                  "visual_prompts": ["Prompt one", "Prompt two"], "status": "review"},
        )
    response = client.post(f"/api/projects/{project['id']}/voiceover?batch=1")
    assert response.status_code == 409
    assert "Approve all ten" in response.json()["detail"]



def test_sound_effect_profile_and_wave_are_deterministic(tmp_path) -> None:
    from app.sound_effects import _effect_profile, _write_effect_track
    assert _effect_profile("Rain falls over the frozen road.") == "rain"
    first, second = tmp_path / "first.wav", tmp_path / "second.wav"
    _write_effect_track(first, 0.25, "wind", 42)
    _write_effect_track(second, 0.25, "wind", 42)
    assert first.read_bytes() == second.read_bytes()
    assert first.stat().st_size > 1000


@pytest.mark.asyncio
async def test_sound_effects_job_creates_mixed_files_and_manifest(tmp_path, monkeypatch) -> None:
    import json
    from app import database, sound_effects
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "sound-effects.sqlite3")
    monkeypatch.setattr(sound_effects, "_output_dir", lambda project_id, batch: tmp_path / "voice")
    monkeypatch.setattr(sound_effects.shutil, "which", lambda name: "/usr/bin/" + name)
    monkeypatch.setattr(sound_effects, "_probe_duration", lambda path: 0.25)
    def fake_mix(voice_path, output_path, effects_path, voice_gain=1.0, effects_gain=0.18):
        output_path.write_bytes(b"mixed-audio")
        return {"duration_seconds": 0.25, "voice_gain": voice_gain, "effects_gain": effects_gain, "ducking": True}
    monkeypatch.setattr(sound_effects, "_mix_day", fake_mix)
    database.initialize_database()
    project = database.create_project("Sound design", "series")
    output = tmp_path / "voice"
    output.mkdir()
    items = []
    for number in range(1, 11):
        database.save_story_day(project["id"], number, f"Day {number}",
            "Rain and wind move across the abandoned road. " * 4, ["Wide shot"], status="approved")
        voice_name = f"day-{number:03d}.mp3"
        (output / voice_name).write_bytes(b"fake voice")
        items.append({"day_number": number, "audio_file": voice_name})
    (output / "manifest.json").write_text(json.dumps({"items": items}), encoding="utf-8")
    progress = []
    await sound_effects.generate_sound_effects_batch(
        {"payload": {"project_id": project["id"], "batch_number": 1}},
        progress.append, lambda: False,
    )
    manifest = json.loads((output / "soundscape-manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["items"]) == 10
    assert manifest["items"][0]["profile"] == "rain"
    assert manifest["items"][0]["effects_gain"] == 0.18
    assert (output / "day-001-mixed.mp3").read_bytes() == b"mixed-audio"
    assert progress[-1] == 95


def test_sound_effects_queue_requires_voiceover_and_approval(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "Sound gate", "format": "series"}).json()
    for number in range(1, 11):
        client.put(
            f"/api/projects/{project['id']}/story-days/{number}",
            json={"title": f"Day {number}", "narration": "Wind crosses the valley. " * 20,
                  "visual_prompts": ["Wide shot"], "status": "review"},
        )
    response = client.post(f"/api/projects/{project['id']}/sound-effects?batch=1")
    assert response.status_code == 409
    assert "Approve all ten" in response.json()["detail"]



def test_sound_effects_api_rejects_levels_that_can_overpower_voice(client, tmp_path, monkeypatch) -> None:
    from pathlib import Path
    from app import main
    project = client.post("/api/projects", json={"title": "Mix levels", "format": "series"}).json()
    for number in range(1, 11):
        client.put(
            f"/api/projects/{project['id']}/story-days/{number}",
            json={"title": f"Day {number}", "narration": "Wind crosses the valley. " * 20,
                  "visual_prompts": ["Wide shot"], "status": "approved"},
        )
    voice_dir = Path.home() / "AppData" / "Local" / "AutoSurvivalEngine" / "projects" / project["id"] / "batch-01" / "voice"
    voice_dir.mkdir(parents=True, exist_ok=True)
    (voice_dir / "manifest.json").write_text('{"items":[]}', encoding="utf-8")
    response = client.post(
        f"/api/projects/{project['id']}/sound-effects?batch=1",
        json={"voice_gain": 0.5, "effects_gain": 0.3},
    )
    assert response.status_code == 422
    assert "9 dB below" in response.json()["detail"]



def test_scene_planner_aligns_narration_visuals_and_sound_cues(tmp_path, monkeypatch) -> None:
    from app import database
    from app.scene_planner import build_scene_plan
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "scene-plan.sqlite3")
    database.initialize_database()
    project = database.create_project("Shot list", "series")
    day = database.save_story_day(
        project["id"], 1, "Storm warning",
        "Rain begins to hammer the shelter. You hear thunder beyond the ridge. "
        "Your boots splash through the flooded doorway.",
        ["Wide establishing shot of a storm over the ridge",
         "Close-up of rain hitting the shelter roof",
         "POV shot of boots splashing through floodwater"],
        status="approved",
    )
    plan = build_scene_plan(day)
    assert plan["scene_count"] == 3
    assert plan["scenes"][0]["shot_type"] == "wide"
    assert plan["scenes"][0]["sound_cue"] == "rain"
    assert plan["scenes"][1]["shot_type"] == "close-up"
    assert plan["scenes"][2]["sound_cue"] == "steps"
    assert all(scene["duration_seconds"] >= 3 for scene in plan["scenes"])
    saved = database.save_scene_plan(project["id"], 1, plan)
    assert saved["scene_count"] == 3
    assert database.fetch_scene_plans(project["id"])[0]["scenes"][1]["visual_prompt"].startswith("Close-up")


def test_scene_plan_batch_api_requires_approved_days_and_persists(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "Shot plan API", "format": "series"}).json()
    for number in range(1, 11):
        client.put(
            f"/api/projects/{project['id']}/story-days/{number}",
            json={"title": f"Day {number}",
                  "narration": "Rain begins to fall. You move toward the shelter.",
                  "visual_prompts": ["Wide shot of the storm", "Close-up of wet boots"],
                  "status": "approved"},
        )
    response = client.post(f"/api/projects/{project['id']}/scene-plans?batch=1")
    assert response.status_code == 200
    data = response.json()
    assert data["days_planned"] == 10
    assert data["scene_count"] == 20
    saved = client.get(f"/api/projects/{project['id']}/scene-plans?batch=1")
    assert saved.status_code == 200
    assert saved.json()["total_days"] == 10
    assert saved.json()["items"][0]["scenes"][0]["sound_cue"] == "rain"


def test_scene_plan_rejects_unapproved_days(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "Review gate", "format": "series"}).json()
    for number in range(1, 11):
        client.put(
            f"/api/projects/{project['id']}/story-days/{number}",
            json={"title": f"Day {number}", "narration": "You wait in the rain.",
                  "visual_prompts": ["Wide storm shot"], "status": "review"},
        )
    response = client.post(f"/api/projects/{project['id']}/scene-plans?batch=1")
    assert response.status_code == 409
    assert "Approve all ten" in response.json()["detail"]


@pytest.mark.asyncio
async def test_image_generation_saves_scene_assets_and_resumes(tmp_path, monkeypatch) -> None:
    import json
    from pathlib import Path
    from app import database, image_generation
    from app.scene_planner import build_scene_plan
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "image-test.sqlite3")
    database.initialize_database()
    project = database.create_project("Image batch", "series")
    database.save_story_bible(project["id"], {
        "setting": "A flooded mountain valley", "protagonist": "A thin stick-man in a red jacket",
        "survival_rules": "", "tone_and_style": "Moody cinematic survival realism",
        "continuity_notes": "",
    })
    for number in range(1, 11):
        day = database.save_story_day(
            project["id"], number, f"Day {number}",
            "You cross the flooded valley. Rain begins to fall.",
            ["Wide establishing shot of the flooded valley"],
            status="approved",
        )
        plan = build_scene_plan(day)
        database.save_scene_plan(project["id"], number, plan)
    output = tmp_path / "images"
    monkeypatch.setattr(image_generation, "_output_dir", lambda project_id, batch: output)
    monkeypatch.setattr(image_generation, "image_is_configured", lambda: True)
    calls = []
    async def fake_image(prompt: str) -> bytes:
        calls.append(prompt)
        return b"\x89PNG\r\n\x1a\n" + b"fake-png-data"
    monkeypatch.setattr(image_generation, "_generate_image", fake_image)
    job = {"payload": {"project_id": project["id"], "batch_number": 1}}
    progress = []
    await image_generation.generate_images_batch(job, progress.append, lambda: False)
    assert len(calls) == 10
    assert len(list(output.glob("*.png"))) == 10
    manifest = json.loads((output / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["total_images"] == 10
    assert all(item["status"] == "generated" for item in manifest["items"])
    saved_plans = database.fetch_scene_plans(project["id"], 1)
    assert all(plan["scenes"][0]["asset_status"] == "generated" for plan in saved_plans)
    await image_generation.generate_images_batch(job, progress.append, lambda: False)
    assert len(calls) == 10


def test_image_queue_requires_configured_provider(client: TestClient, monkeypatch) -> None:
    from app import main
    monkeypatch.delitem(main.worker.handlers, "images", raising=False)
    project = client.post("/api/projects", json={"title": "Image provider gate", "format": "series"}).json()
    response = client.post(f"/api/projects/{project['id']}/images?batch=1")
    assert response.status_code == 503
    assert "ASE_IMAGE_MODEL" in response.json()["detail"]


def test_image_asset_route_rejects_invalid_names(client: TestClient) -> None:
    project = client.post("/api/projects", json={"title": "Image file route", "format": "series"}).json()
    response = client.get(f"/api/projects/{project['id']}/images/../../secret.png?batch=1")
    assert response.status_code in {400, 404, 422}


@pytest.mark.asyncio
async def test_video_renderer_creates_ten_resumable_daily_clips(tmp_path, monkeypatch) -> None:
    import json
    from app import database, video_rendering
    from app.scene_planner import build_scene_plan

    monkeypatch.setattr(database, "DB_PATH", tmp_path / "video.sqlite3")
    database.initialize_database()
    project = database.create_project("Video render", "series")
    base = tmp_path / "project"
    voice_dir = base / "voice"
    images_dir = base / "images"
    voice_dir.mkdir(parents=True)
    images_dir.mkdir(parents=True)
    monkeypatch.setattr(video_rendering, "_base_dir", lambda project_id, batch: base)
    monkeypatch.setattr(video_rendering.shutil, "which", lambda name: "/usr/bin/" + name)

    voice_items = []
    for number in range(1, 11):
        day = database.save_story_day(
            project["id"], number, f"Day {number}",
            "You cross the frozen valley and protect your supplies.",
            ["Wide shot of the frozen valley"], status="approved",
        )
        plan = build_scene_plan(day)
        image_name = f"day-{number:03d}-shot-01.png"
        (images_dir / image_name).write_bytes(b"fake image")
        plan["scenes"][0]["asset_status"] = "generated"
        plan["scenes"][0]["image_file"] = image_name
        database.save_scene_plan(project["id"], number, plan)
        audio_name = f"day-{number:03d}.mp3"
        (voice_dir / audio_name).write_bytes(b"fake audio")
        voice_items.append({"day_number": number, "audio_file": audio_name})
    (voice_dir / "manifest.json").write_text(
        json.dumps({"items": voice_items}), encoding="utf-8"
    )

    rendered = []
    def fake_render(day_number, scenes, image_root, audio_path, output_path, srt_path):
        output_path.write_bytes(b"fake mp4")
        srt_path.write_text("1\\n00:00:00,000 --> 00:00:01,000\\nCaption", encoding="utf-8")
        rendered.append(day_number)
        return {"day_number": day_number, "video_file": output_path.name,
                "subtitle_file": srt_path.name, "source_signature": []}

    monkeypatch.setattr(video_rendering, "_render_day", fake_render)
    progress = []
    await video_rendering.render_video_batch(
        {"payload": {"project_id": project["id"], "batch_number": 1}},
        progress.append, lambda: False,
    )
    manifest = json.loads((base / "video" / "manifest.json").read_text(encoding="utf-8"))
    assert rendered == list(range(1, 11))
    assert len(manifest["items"]) == 10
    assert manifest["format"] == "daily_vertical_clips_not_a_batch_short"
    assert progress[-1] == 95


def test_video_render_queue_requires_generated_images_and_voiceover(client: TestClient) -> None:
    project = client.post(
        "/api/projects", json={"title": "Video queue gate", "format": "series"}
    ).json()
    response = client.post(f"/api/projects/{project['id']}/render-video?batch=1")
    assert response.status_code == 409
    assert "voiceover" in response.json()["detail"].lower()


@pytest.mark.asyncio
async def test_editorial_short_script_is_saved_and_word_count_is_checked(tmp_path, monkeypatch) -> None:
    import json
    from app import database, editorial
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "editorial-short.sqlite3")
    database.initialize_database()
    project = database.create_project("Short editorial", "series")
    database.save_story_bible(project["id"], {"setting": "Frozen valley"})
    for number in range(1, 11):
        database.save_story_day(
            project["id"], number, f"Day {number}",
            f"You cross the frozen valley on day {number}, ration your water, and follow the radio signal. " * 3,
            ["Wide cinematic frozen valley", "Close-up of radio"], status="approved",
        )
    narration = " ".join(["You follow the signal through the frozen valley."] * 14)
    async def fake_chat_json(messages):
        prompt = json.loads(messages[1]["content"])
        assert prompt["batch"] == 1
        return {"title": "The Signal", "narration": narration,
                "visual_beats": [f"Visual beat {number}" for number in range(1, 7)]}
    monkeypatch.setattr(editorial, "chat_json", fake_chat_json)
    progress = []
    await editorial.generate_batch_short_script(
        {"payload": {"project_id": project["id"], "batch_number": 1}},
        progress.append, lambda: False,
    )
    saved = editorial.read_editorial_script(project["id"], 1)
    assert saved["format"] == "youtube_short"
    assert 105 <= saved["word_count"] <= 125
    assert saved["estimated_duration_seconds"] > 0
    assert len(saved["visual_beats"]) == 6
    assert progress[-1] == 95


@pytest.mark.asyncio
async def test_editorial_long_script_requires_all_100_approved_days(tmp_path, monkeypatch) -> None:
    from app import database, editorial
    monkeypatch.setattr(database, "DB_PATH", tmp_path / "editorial-long.sqlite3")
    database.initialize_database()
    project = database.create_project("Long editorial", "series")
    database.save_story_day(
        project["id"], 1, "The beginning", "You wake in the snow and find a trail.",
        ["A snow-covered forest"], status="approved",
    )
    with pytest.raises(editorial.EditorialError, match="complete 100-day story"):
        await editorial.generate_long_script(
            {"payload": {"project_id": project["id"]}}, lambda _: None, lambda: False
        )


def test_editorial_short_queue_requires_approved_batch(client: TestClient, monkeypatch) -> None:
    from app.main import worker
    worker.handlers["short_script"] = lambda *_args: None
    project = client.post(
        "/api/projects", json={"title": "Editorial gate", "format": "series"}
    ).json()
    response = client.post(
        f"/api/projects/{project['id']}/editorial/short-script?batch=1"
    )
    assert response.status_code == 409
    assert "ten story days" in response.json()["detail"]
    worker.handlers.pop("short_script", None)


@pytest.mark.asyncio
async def test_editorial_voiceover_is_saved_and_resumes_when_script_is_unchanged(tmp_path, monkeypatch) -> None:
    import json
    from app import editorial_voiceover

    monkeypatch.setattr(
        editorial_voiceover, "read_editorial_script",
        lambda project_id, batch=None: {"narration": "You follow the signal through the frozen valley.", "word_count": 9},
    )
    monkeypatch.setattr(
        editorial_voiceover, "_editorial_dir",
        lambda project_id, script_type, batch: tmp_path / ("short" if script_type == "short" else "long"),
    )
    calls = []

    class FakeCommunicate:
        def __init__(self, text, voice, rate, pitch):
            assert voice == "en-US-GuyNeural"
            calls.append(text)

        async def save(self, path):
            from pathlib import Path
            Path(path).write_bytes(b"editorial-mp3")

    monkeypatch.setattr(editorial_voiceover.edge_tts, "Communicate", FakeCommunicate)
    job = {"payload": {"project_id": "project-1", "script_type": "short", "batch_number": 2}}
    progress = []
    await editorial_voiceover.generate_editorial_voiceover(job, progress.append, lambda: False)
    await editorial_voiceover.generate_editorial_voiceover(job, progress.append, lambda: False)
    output = tmp_path / "short"
    assert (output / "short-voice.mp3").read_bytes() == b"editorial-mp3"
    manifest = json.loads((output / "voiceover-manifest.json").read_text(encoding="utf-8"))
    assert manifest["script_type"] == "short"
    assert manifest["batch_number"] == 2
    assert len(calls) == 1
    assert editorial_voiceover.editorial_voiceover_status("project-1", "short", 2)["status"] == "generated"


def test_editorial_voiceover_queue_requires_saved_script(client: TestClient, monkeypatch) -> None:
    from app import main
    project = client.post("/api/projects", json={"title": "Editorial voice gate", "format": "series"}).json()
    monkeypatch.setattr(main, "read_editorial_script", lambda project_id, batch=None: None)
    response = client.post(f"/api/projects/{project['id']}/editorial/short-voiceover?batch=1")
    assert response.status_code == 409
    assert "script first" in response.json()["detail"]


def test_editorial_subtitle_chunks_preserve_all_narration(tmp_path) -> None:
    from app.editorial_video import _split_sentences, _write_editorial_srt

    narration = "The road is gone. You follow the river. A light appears beyond the trees."
    chunks = _split_sentences(narration, 2)
    assert len(chunks) == 2
    assert "The road is gone." in chunks[0]
    assert "A light appears beyond the trees." in chunks[1]
    subtitle = tmp_path / "short.srt"
    _write_editorial_srt(subtitle, narration, 48.0, 2)
    saved = subtitle.read_text(encoding="utf-8-sig")
    assert "00:00:00,000 -->" in saved
    assert "A light appears beyond the trees." in saved


def test_editorial_slideshow_builds_vertical_or_horizontal_ffmpeg_command(tmp_path, monkeypatch) -> None:
    from app import editorial_video

    images = []
    for index in range(3):
        path = tmp_path / f"image-{index}.png"
        path.write_bytes(b"image")
        images.append(path)
    audio = tmp_path / "voice.mp3"
    audio.write_bytes(b"audio")
    output = tmp_path / "final.mp4"
    subtitles = tmp_path / "final.srt"
    monkeypatch.setattr(editorial_video.shutil, "which", lambda name: "ffmpeg" if name == "ffmpeg" else "ffprobe")
    monkeypatch.setattr(editorial_video, "_probe_duration", lambda path: 48.0)
    captured = {}

    def fake_run(command, **kwargs):
        captured["command"] = command
        return None

    monkeypatch.setattr(editorial_video.subprocess, "run", fake_run)
    result = editorial_video._render_slideshow(
        images, audio, output, subtitles, "You cross the valley. You find shelter.", 1080, 1920
    )
    command = captured["command"]
    assert "scale=1080:1920:force_original_aspect_ratio=increase" in command[command.index("-filter_complex") + 1]
    second_map = command.index("-map", command.index("-map") + 1)
    assert command[second_map + 1] == "3:a:0"
    assert result["resolution"] == "1080x1920"
    assert subtitles.is_file()
    assert "You find shelter." in subtitles.read_text(encoding="utf-8-sig")


@pytest.mark.asyncio
async def test_editorial_video_worker_requires_current_voiceover(monkeypatch) -> None:
    from app import editorial_video

    monkeypatch.setattr(editorial_video, "read_editorial_script", lambda project_id, batch=None: {
        "narration": "You keep moving through the storm."
    })
    monkeypatch.setattr(editorial_video.database, "fetch_story_days", lambda project_id, batch=None: [])
    with pytest.raises(editorial_video.EditorialVideoError, match="source story days"):
        await editorial_video.render_editorial_video(
            {"payload": {"project_id": "00000000-0000-0000-0000-000000000001",
                         "script_type": "short", "batch_number": 1}},
            lambda value: None, lambda: False,
        )
