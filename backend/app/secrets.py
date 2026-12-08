import secrets

import keyring

SERVICE_NAME = "lifeos"
LOCAL_API_TOKEN_NAME = "local-api-token"


class SecretStorageError(RuntimeError):
    """Raised when secure credential storage is unavailable."""


def _ensure_windows_credential_manager() -> None:
    try:
        backend = keyring.get_keyring()
    except Exception:
        raise SecretStorageError("Windows Credential Manager is unavailable.") from None

    backend_module = type(backend).__module__
    backend_name = type(backend).__name__

    if backend_module != "keyring.backends.Windows" or backend_name != "WinVaultKeyring":
        raise SecretStorageError("The Windows Credential Manager backend is not active.")


def credential_storage_available() -> bool:
    """Check the storage provider without reading a credential."""
    try:
        _ensure_windows_credential_manager()
    except SecretStorageError:
        return False
    return True


def get_secret(name: str) -> str | None:
    _ensure_windows_credential_manager()
    try:
        return keyring.get_password(SERVICE_NAME, name)
    except Exception:
        raise SecretStorageError("Could not access Windows Credential Manager.") from None


def set_secret(name: str, value: str) -> None:
    _ensure_windows_credential_manager()
    try:
        keyring.set_password(SERVICE_NAME, name, value)
    except Exception:
        raise SecretStorageError("Could not store the credential securely.") from None


def delete_secret(name: str) -> None:
    _ensure_windows_credential_manager()
    try:
        keyring.delete_password(SERVICE_NAME, name)
    except keyring.errors.PasswordDeleteError:
        pass
    except Exception:
        raise SecretStorageError("Could not remove the credential securely.") from None


def get_or_create_local_api_token() -> str:
    """Retrieve the local API token or securely create it once."""
    _ensure_windows_credential_manager()

    try:
        existing_token = keyring.get_password(
            SERVICE_NAME,
            LOCAL_API_TOKEN_NAME,
        )
    except Exception:
        raise SecretStorageError("Could not access Windows Credential Manager.") from None

    if existing_token is not None:
        if not (
            isinstance(existing_token, str)
            and existing_token.isascii()
            and existing_token.isprintable()
            and existing_token.strip() == existing_token
            and existing_token
        ):
            raise SecretStorageError("The stored local API credential is invalid.")
        return existing_token

    new_token = secrets.token_urlsafe(32)

    try:
        keyring.set_password(
            SERVICE_NAME,
            LOCAL_API_TOKEN_NAME,
            new_token,
        )
    except Exception:
        raise SecretStorageError("Could not store the local API credential securely.") from None

    return new_token
