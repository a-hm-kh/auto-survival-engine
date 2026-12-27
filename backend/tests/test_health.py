from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok() -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_dashboard_returns_unconnected_channel_state() -> None:
    response = client.get("/api/dashboard")
    assert response.status_code == 200
    assert response.json()["channel_connected"] is False
    assert response.json()["analytics_available"] is False


def test_automation_pause_state_can_be_changed() -> None:
    paused = client.post("/api/automation/pause", json={"paused": True})
    assert paused.status_code == 200
    assert paused.json()["paused"] is True
    resumed = client.post("/api/automation/pause", json={"paused": False})
    assert resumed.status_code == 200
    assert resumed.json()["paused"] is False
