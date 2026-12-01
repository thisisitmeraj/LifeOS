import pytest

from app import secrets as secret_module
from app.secrets import (
    LOCAL_API_TOKEN_NAME,
    SERVICE_NAME,
    SecretStorageError,
    get_or_create_local_api_token,
)


@pytest.fixture
def fake_credential_manager(monkeypatch):
    credentials = {}

    monkeypatch.setattr(
        secret_module,
        "_ensure_windows_credential_manager",
        lambda: None,
    )

    def fake_get_password(service, username):
        return credentials.get((service, username))

    def fake_set_password(service, username, password):
        credentials[(service, username)] = password

    monkeypatch.setattr(
        secret_module.keyring,
        "get_password",
        fake_get_password,
    )
    monkeypatch.setattr(
        secret_module.keyring,
        "set_password",
        fake_set_password,
    )

    return credentials


def test_existing_token_is_reused(fake_credential_manager):
    expected = "existing-test-token"
    fake_credential_manager[(SERVICE_NAME, LOCAL_API_TOKEN_NAME)] = expected

    actual = get_or_create_local_api_token()

    assert actual == expected


def test_missing_token_is_generated_and_stored(fake_credential_manager):
    token = get_or_create_local_api_token()

    assert isinstance(token, str)
    assert len(token) >= 40
    assert fake_credential_manager[(SERVICE_NAME, LOCAL_API_TOKEN_NAME)] == token


@pytest.mark.parametrize("invalid", ["", "line\nbreak", " token", "non-ascii-\u2603"])
def test_invalid_stored_token_fails_before_startup(fake_credential_manager, invalid):
    fake_credential_manager[(SERVICE_NAME, LOCAL_API_TOKEN_NAME)] = invalid
    with pytest.raises(SecretStorageError, match="credential is invalid"):
        get_or_create_local_api_token()


def test_credential_read_failure_fails_closed(monkeypatch):
    monkeypatch.setattr(
        secret_module,
        "_ensure_windows_credential_manager",
        lambda: None,
    )

    def fail_read(service, username):
        raise RuntimeError("simulated credential read failure")

    monkeypatch.setattr(secret_module.keyring, "get_password", fail_read)

    with pytest.raises(SecretStorageError) as error:
        get_or_create_local_api_token()

    assert "simulated" not in str(error.value)


def test_credential_write_failure_fails_closed(monkeypatch):
    monkeypatch.setattr(
        secret_module,
        "_ensure_windows_credential_manager",
        lambda: None,
    )
    monkeypatch.setattr(
        secret_module.keyring,
        "get_password",
        lambda service, username: None,
    )

    def fail_write(service, username, password):
        raise RuntimeError("simulated credential write failure")

    monkeypatch.setattr(secret_module.keyring, "set_password", fail_write)

    with pytest.raises(SecretStorageError) as error:
        get_or_create_local_api_token()

    assert "simulated" not in str(error.value)


def test_wrong_credential_backend_fails_closed(monkeypatch):
    class InsecureBackend:
        pass

    monkeypatch.setattr(
        secret_module.keyring,
        "get_keyring",
        lambda: InsecureBackend(),
    )

    with pytest.raises(SecretStorageError):
        secret_module._ensure_windows_credential_manager()
