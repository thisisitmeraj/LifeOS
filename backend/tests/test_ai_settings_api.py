import pytest
from sqlalchemy import select

from app import secrets
from app.db.models import AuditLog, Source


@pytest.fixture
def ai_client(local_api, monkeypatch):
    credentials = {}
    monkeypatch.setattr(secrets, "_ensure_windows_credential_manager", lambda: None)
    monkeypatch.setattr(
        secrets.keyring, "get_password", lambda service, name: credentials.get(name)
    )
    monkeypatch.setattr(
        secrets.keyring,
        "set_password",
        lambda service, name, value: credentials.__setitem__(name, value),
    )
    monkeypatch.setattr(
        secrets.keyring, "delete_password", lambda service, name: credentials.pop(name, None)
    )
    return local_api


def test_settings_default_and_write_only_key(ai_client):
    response = ai_client.get("/api/v1/settings/ai")
    assert response.status_code == 200
    assert response.json()["ai_mode"] == "rules_only"
    assert response.json()["gemini_key_configured"] is False
    assert (
        ai_client.put("/api/v1/settings/ai/gemini-key", json={"value": "synthetic-key"}).status_code
        == 204
    )
    saved = ai_client.get("/api/v1/settings/ai").json()
    assert saved["gemini_key_configured"] is True
    assert "synthetic-key" not in str(saved)


def test_settings_validation_and_opt_in(ai_client):
    route = "/api/v1/settings/ai"
    assert (
        ai_client.put(
            route,
            json={"ai_mode": "external", "ai_daily_call_budget": 2, "ai_daily_cost_budget_usd": 1},
        ).status_code
        == 422
    )
    assert (
        ai_client.put(
            route,
            json={
                "ai_mode": "external_optional",
                "ai_daily_call_budget": 2,
                "ai_daily_cost_budget_usd": 1,
            },
        ).status_code
        == 200
    )


def source_for(client):
    from app.db.session import get_db

    db = next(client.app.dependency_overrides[get_db]())
    source = Source(type="pasted", display_name="Permission test")
    db.add(source)
    db.commit()
    source_id = source.id
    db.close()
    return source_id


def test_source_external_ai_permission_grant_revoke_and_audit(ai_client):
    from app.db.session import get_db

    source_id = source_for(ai_client)
    db = next(ai_client.app.dependency_overrides[get_db]())
    source = db.get(Source, source_id)
    assert source.allow_external_ai is False
    db.close()

    route = f"/api/v1/settings/ai/sources/{source_id}/permission"
    granted = ai_client.put(route, json={"allow_external_ai": True})
    assert granted.status_code == 200
    assert granted.json() == {"source_id": source_id, "allow_external_ai": True}
    revoked = ai_client.put(route, json={"allow_external_ai": False})
    assert revoked.status_code == 200
    assert revoked.json() == {"source_id": source_id, "allow_external_ai": False}
    assert set(revoked.json()) == {"source_id", "allow_external_ai"}

    db = next(ai_client.app.dependency_overrides[get_db]())
    entries = sorted(
        db.scalars(select(AuditLog).where(AuditLog.entity_id == source_id)),
        key=lambda entry: entry.id,
    )
    assert [entry.before["allow_external_ai"] for entry in entries] == [False, True]
    assert [entry.after["allow_external_ai"] for entry in entries] == [True, False]
    assert all(
        entry.actor == "user"
        and entry.entity_type == "source"
        and entry.action == "source_external_ai_permission"
        for entry in entries
    )
    db.close()


def test_source_external_ai_permission_unknown_id_and_auth(ai_client):
    route = "/api/v1/settings/ai/sources/999999/permission"
    assert ai_client.put(route, json={"allow_external_ai": True}).status_code == 404
    assert (
        ai_client.put(
            route,
            json={"allow_external_ai": True},
            headers={"X-LifeOS-Token": ""},
        ).status_code
        == 401
    )
