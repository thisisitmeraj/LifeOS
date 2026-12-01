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


def test_wrong_token_is_rejected():
    response = client.get(
        "/health",
        headers={
            "Host": "127.0.0.1",
            "X-LifeOS-Token": "wrong-token",
        },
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


def test_host_with_port_is_accepted():
    for host in ("127.0.0.1:8000", "localhost:8000"):
        response = client.get(
            "/health",
            headers={
                "Host": host,
                "X-LifeOS-Token": TEST_TOKEN,
            },
        )
        assert response.status_code == 200


def test_invalid_host_is_rejected():
    for host in (
        "example.com",
        "",
        "127.0.0.1@example.com",
        "localhost/path",
        "localhost:",
        "localhost:65536",
    ):
        response = client.get(
            "/health",
            headers={
                "Host": host,
                "X-LifeOS-Token": TEST_TOKEN,
            },
        )
        assert response.status_code == 400


def test_non_ascii_token_is_rejected():
    response = client.get(
        "/health",
        headers=[(b"host", b"localhost"), (b"x-lifeos-token", bytes([255]))],
    )
    assert response.status_code == 401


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
    for origin in ("http://localhost:3000", "http://127.0.0.1:3000"):
        response = client.get(
            "/health",
            headers={
                "Host": "127.0.0.1",
                "X-LifeOS-Token": TEST_TOKEN,
                "Origin": origin,
            },
        )
        assert response.status_code == 200
        assert response.headers["access-control-allow-origin"] == origin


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
