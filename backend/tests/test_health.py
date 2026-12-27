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
