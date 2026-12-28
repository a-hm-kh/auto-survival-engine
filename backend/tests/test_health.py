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
