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
    projects = client.get("/api/projects").json()
    assert projects["total"] == 1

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
