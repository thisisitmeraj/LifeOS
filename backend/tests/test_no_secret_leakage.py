import logging
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app import secrets as secret_module
from app.db.base import Base
from app.db.models import AuditLog, Setting
from app.main import app
from app.secrets import SecretStorageError, get_or_create_local_api_token
from app.services.audit import write_audit_entry


def test_secret_never_leaks_to_logs_db_disk_or_http_responses(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    secret_token = "super-secret-lifeos-token-do-not-leak-987654321"
    credentials: dict[tuple[str, str], str] = {}

    monkeypatch.setattr(secret_module, "_ensure_windows_credential_manager", lambda: None)
    monkeypatch.setattr(
        secret_module.keyring,
        "get_password",
        lambda service, username: credentials.get((service, username)),
    )
    monkeypatch.setattr(
        secret_module.keyring,
        "set_password",
        lambda service, username, password: credentials.__setitem__((service, username), password),
    )

    with caplog.at_level(logging.DEBUG):
        generated_token = get_or_create_local_api_token()
        assert (
            generated_token
            == credentials[(secret_module.SERVICE_NAME, secret_module.LOCAL_API_TOKEN_NAME)]
        )

        # Test HTTP responses (valid, unauthorized, invalid host, missing server token)
        client = TestClient(app)
        monkeypatch.setenv("LIFEOS_LOCAL_API_TOKEN", secret_token)

        responses = [
            client.get("/health", headers={"Host": "127.0.0.1"}),
            client.get(
                "/health",
                headers={"Host": "127.0.0.1", "X-LifeOS-Token": "wrong-token"},
            ),
            client.get(
                "/health",
                headers={"Host": "evil.example", "X-LifeOS-Token": secret_token},
            ),
            client.get(
                "/health",
                headers={"Host": "127.0.0.1", "X-LifeOS-Token": secret_token},
            ),
        ]

        monkeypatch.delenv("LIFEOS_LOCAL_API_TOKEN", raising=False)
        responses.append(
            client.get(
                "/health",
                headers={"Host": "127.0.0.1", "X-LifeOS-Token": secret_token},
            )
        )

        for response in responses:
            assert secret_token not in response.text
            for header_name, header_value in response.headers.items():
                assert secret_token not in header_name
                assert secret_token not in header_value

        # Test error path when keyring fails with secret-bearing inner exception
        def fail_with_secret(service: str, username: str) -> str:
            raise RuntimeError(f"keyring internal failure: {secret_token}")

        monkeypatch.setattr(secret_module.keyring, "get_password", fail_with_secret)
        with pytest.raises(SecretStorageError) as exc_info:
            get_or_create_local_api_token()
        assert secret_token not in str(exc_info.value)

        # Test temp SQLite database + filesystem directory scan
        db_dir = tmp_path / "db"
        db_dir.mkdir(parents=True, exist_ok=True)
        db_path = db_dir / "lifeos_test.db"
        engine = create_engine(f"sqlite:///{db_path.as_posix()}")
        Base.metadata.create_all(engine)

        with Session(engine) as session:
            write_audit_entry(
                session,
                actor="system",
                action="security_check",
                entity_type="system",
                details={"status": "ok"},
            )
            session.add(Setting(key="ai_mode", value="rules_only"))
            session.commit()

            audit_rows = session.scalars(select(AuditLog)).all()
            setting_rows = session.scalars(select(Setting)).all()
            assert len(audit_rows) == 1
            assert len(setting_rows) == 1

        engine.dispose()

    # Verify logs contain neither secret
    for record in caplog.records:
        message = record.getMessage()
        assert secret_token not in message
        assert generated_token not in message

    # Verify disk files under temp data dir contain neither secret
    for file_path in tmp_path.rglob("*"):
        if file_path.is_file():
            raw_bytes = file_path.read_bytes()
            assert secret_token.encode("utf-8") not in raw_bytes
            assert generated_token.encode("utf-8") not in raw_bytes


def test_env_example_contains_no_secret_names_or_values() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    env_example = (repo_root / ".env.example").read_text(encoding="utf-8")

    for raw_line in env_example.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        var_name = line.split("=", 1)[0].strip().upper()
        for forbidden in ("TOKEN", "SECRET", "API_KEY", "KEY", "PASSWORD", "OAUTH"):
            assert forbidden not in var_name


def test_only_secrets_module_touches_keyring() -> None:
    app_dir = Path(__file__).resolve().parents[1] / "app"
    for py_file in app_dir.rglob("*.py"):
        if py_file.name == "secrets.py":
            continue
        content = py_file.read_text(encoding="utf-8")
        assert "keyring" not in content, f"Unexpected keyring reference in {py_file}"


def test_local_api_token_not_referenced_in_app_config() -> None:
    repo_root = Path(__file__).resolve().parents[2]
    config_text = (repo_root / "backend" / "app" / "config.py").read_text(encoding="utf-8")
    assert "LIFEOS_LOCAL_API_TOKEN" not in config_text
