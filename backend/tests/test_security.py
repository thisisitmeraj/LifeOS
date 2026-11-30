import pytest
from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

TEST_TOKEN = "lifeos-test-token"


@pytest.fixture(autouse=True)
def configure_test_token(monkeypatch):
    monkeypatch.setenv("LIFEOS_LOCAL_API_TOKEN", TEST_TOKEN)


def test_health_requires_token():
    response = client.get(
        "/health",
        headers={"Host": "127.0.0.1"},
    )
    assert response.status_code == 401


def test_health_accepts_valid_token():
    response = client.get(
        "/health",
        headers={
            "Host": "127.0.0.1",
            "X-LifeOS-Token": TEST_TOKEN,
        },
    )
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_invalid_host_is_rejected():
    response = client.get(
        "/health",
        headers={
            "Host": "example.com",
            "X-LifeOS-Token": TEST_TOKEN,
        },
    )
    assert response.status_code == 400


def test_localhost_host_is_accepted():
    response = client.get(
        "/health",
        headers={
            "Host": "localhost",
            "X-LifeOS-Token": TEST_TOKEN,
        },
    )
    assert response.status_code == 200


def test_missing_server_token_fails_closed(monkeypatch):
    monkeypatch.delenv("LIFEOS_LOCAL_API_TOKEN", raising=False)

    response = client.get(
        "/health",
        headers={
            "Host": "127.0.0.1",
            "X-LifeOS-Token": TEST_TOKEN,
        },
    )
    assert response.status_code == 503


def test_allowed_origin_receives_cors_header():
    response = client.get(
        "/health",
        headers={
            "Host": "127.0.0.1",
            "X-LifeOS-Token": TEST_TOKEN,
            "Origin": "http://localhost:3000",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == ("http://localhost:3000")


def test_disallowed_origin_does_not_receive_cors_permission():
    response = client.get(
        "/health",
        headers={
            "Host": "127.0.0.1",
            "X-LifeOS-Token": TEST_TOKEN,
            "Origin": "http://evil.example",
        },
    )
    assert response.status_code == 200
    assert "access-control-allow-origin" not in response.headers
