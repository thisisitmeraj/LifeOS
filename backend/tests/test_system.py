import sqlite3
from contextlib import closing

from app import config
from app.services import system


def test_system_status_reports_storage_without_reading_credentials(local_api, monkeypatch):
    monkeypatch.setattr(system, "credential_storage_available", lambda: False)
    response = local_api.get("/api/v1/system/status")
    assert response.status_code == 200
    status = response.json()
    assert status["database_ok"] and status["ai_mode"] == "rules_only"
    assert not status["credential_storage_available"]
    assert status["disk_free_bytes"] > 0 and status["versions"]["sqlite"]
    assert str(config.DATA_DIR) not in response.text


def test_verified_backup_and_filtered_audit(local_api):
    response = local_api.post("/api/v1/system/backup")
    assert response.status_code == 201
    path = config.DATA_DIR / "backups" / response.json()["filename"]
    with closing(sqlite3.connect(path)) as snapshot:
        assert snapshot.execute("PRAGMA integrity_check").fetchone() == ("ok",)
        assert snapshot.execute("SELECT count(*) FROM audit_log").fetchone() == (0,)
    audit = local_api.get("/api/v1/audit", params={"entity": "system"}).json()
    assert len(audit) == 1
    assert audit[0]["details"]["filename"] == path.name
    assert audit[0]["timestamp"].endswith("Z")
    for params in ({"entity": "task"}, {"to": "2000-01-01T00:00:00Z"}, {"offset": 1}):
        assert local_api.get("/api/v1/audit", params=params).json() == []
    assert local_api.get("/api/v1/audit", params={"from": "2000-01-01T00:00:00"}).status_code == 422


def test_backup_missing_source(local_api, monkeypatch):
    monkeypatch.setattr(config, "DATABASE_PATH", config.DATA_DIR / "missing.db")
    response = local_api.post("/api/v1/system/backup")
    assert response.status_code == 404
    assert response.json()["error"]["message"]
    assert not config.DATABASE_PATH.exists()
