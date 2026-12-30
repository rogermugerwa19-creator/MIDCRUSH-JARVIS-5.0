from fastapi.testclient import TestClient

from jarvis_companion.main import app


def test_companion_health_endpoint_returns_expected_payload() -> None:
    client = TestClient(app)

    response = client.get("/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "companion": "midcrush-jarvis-companion",
    }
