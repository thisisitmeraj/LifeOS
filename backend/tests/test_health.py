from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_returns_ok(monkeypatch) -> None:
    test_token = "lifeos-test-token"
    monkeypatch.setenv("LIFEOS_LOCAL_API_TOKEN", test_token)

    response = client.get(
        "/health",
        headers={
            "Host": "127.0.0.1",
            "X-LifeOS-Token": test_token,
        },
    )

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
