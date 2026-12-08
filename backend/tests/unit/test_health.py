from fastapi.testclient import TestClient

from app.main import app


def test_health_check() -> None:
    """GET /health returns 200 OK with status ok."""
    client = TestClient(app)
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
