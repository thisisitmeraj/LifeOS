import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config

from app import config

BASE = "/api/v1"
PROFILE = {
    "name": "Fixture",
    "timezone": "Asia/Kolkata",
    "locale": "en-IN",
    "max_daily_study_hours": 3.5,
    "buffer_minutes": None,
}
AREA = {"name": "Course", "type": "academic", "color": "#012abc", "active": True}
RULE = {
    "weekday": 0,
    "start_time": "08:30",
    "end_time": "12:00",
    "kind": "available",
    "valid_from": "2026-11-30",
    "valid_to": "2026-12-07",
}
EXCEPTION = {
    "start_date": "2026-12-07",
    "end_date": "2026-12-07",
    "kind": "unavailable",
    "reason": "Day off",
}


def test_single_profile_validation_and_audit(local_api):
    path = f"{BASE}/profile"
    assert local_api.get(path).json() is None
    for updates in (
        {"timezone": "MadeUp/Zone"},
        {"locale": " "},
        {"buffer_minutes": -1},
        {"max_daily_study_hours": 25},
        {"secret_field": "not accepted"},
    ):
        assert local_api.put(path, json=PROFILE | updates).status_code == 422
    assert local_api.put(path, json=PROFILE).json()["id"] == 1
    assert local_api.put(path, json=PROFILE | {"name": "Updated"}).json()["id"] == 1
    assert local_api.get(path).json()["name"] == "Updated"
    entries = local_api.get(f"{BASE}/audit?entity=profile").json()
    assert [entry["action"] for entry in entries] == ["update", "create"]
    assert entries[0]["before"]["name"] == "Fixture"
    assert entries[0]["details"] == {"source": "manual"}


@pytest.mark.parametrize(
    ("route", "payload"),
    [("areas", AREA), ("availability/rules", RULE), ("availability/exceptions", EXCEPTION)],
)
def test_collection_lifecycle(local_api, route, payload):
    path = f"{BASE}/{route}"
    result = local_api.post(path, json=payload)
    assert result.status_code == 201
    item = path + "/" + str(result.json()["id"])
    assert local_api.get(item).json() == result.json()
    assert local_api.get(path).json() == [result.json()]
    assert local_api.put(item, json=payload).status_code == 200
    assert local_api.delete(item).status_code == 204
    assert local_api.get(item).status_code == 404
    assert local_api.get(path).json() == []
    assert local_api.get(path, params={"include_deleted": True}).json()[0]["deleted_at"]
    assert local_api.post(item + "/restore").json()["deleted_at"] is None
    assert local_api.get(item).status_code == 200


def test_define_a_week_and_change_area(local_api):
    areas = BASE + "/areas"
    rules = BASE + "/availability/rules"
    exceptions = BASE + "/availability/exceptions"
    slots = BASE + "/availability/free-slots"
    area_id = local_api.post(areas, json=AREA).json()["id"]
    rule_id = local_api.post(rules, json=RULE | {"area_id": area_id}).json()["id"]
    busy = RULE | {"start_time": "10:00", "end_time": "11:00", "kind": "busy_fixed"}
    assert local_api.post(rules, json=busy).status_code == 201
    assert local_api.post(exceptions, json=EXCEPTION).status_code == 201

    def day(value):
        return local_api.get(slots, params={"date": value}).json()["slots"]

    assert day("2026-11-30") == [
        {"start_time": "08:30", "end_time": "10:00"},
        {"start_time": "11:00", "end_time": "12:00"},
    ]
    for value in ("2026-12-01", "2026-12-07", "2026-12-14"):
        assert day(value) == []
    area = f"{areas}/{area_id}"
    assert local_api.put(area, json=AREA | {"active": False}).status_code == 200
    assert day("2026-11-30") == []
    assert local_api.delete(area).status_code == 409
    item = f"{rules}/{rule_id}"
    assert local_api.delete(item).status_code == 204
    assert local_api.delete(area).status_code == 204
    assert local_api.post(item + "/restore").status_code == 409
    assert local_api.post(area + "/restore").status_code == 200
    assert local_api.post(item + "/restore").status_code == 200


def test_invalid_rules_and_opposing_exceptions(local_api):
    rules = BASE + "/availability/rules"
    assert local_api.get(f"{BASE}/areas/{2**63}").status_code == 422
    assert local_api.get(f"{BASE}/audit?offset={2**63}").status_code == 422
    for updates in (
        {"weekday": 7},
        {"start_time": "13:00"},
        {"valid_to": "2020-01-01"},
        {"end_time": "24:01"},
        {"kind": "unknown"},
        {"area_id": 2**63},
    ):
        assert local_api.post(rules, json=RULE | updates).status_code == 422
    assert local_api.post(rules, json=RULE | {"area_id": 999}).status_code == 409
    path = BASE + "/availability/exceptions"
    extra = EXCEPTION | {"kind": "extra_available"}
    item = path + "/" + str(local_api.post(path, json=extra).json()["id"])
    assert local_api.get(BASE + "/availability/free-slots?date=2026-12-07").json()["slots"] == [
        {"start_time": "00:00", "end_time": "24:00"}
    ]
    assert local_api.post(path, json=EXCEPTION).status_code == 409
    assert local_api.delete(item).status_code == 204
    assert local_api.post(path, json=EXCEPTION).status_code == 201
    assert local_api.post(item + "/restore").status_code == 409


def test_concurrent_opposing_exceptions_preserve_consistency(local_api):
    def create(kind):
        return local_api.post(
            BASE + "/availability/exceptions", json=EXCEPTION | {"kind": kind}
        ).status_code

    with ThreadPoolExecutor(max_workers=2) as workers:
        assert sorted(workers.map(create, ["unavailable", "extra_available"])) == [201, 409]


def test_failed_audit_rolls_back_profile(local_api):
    with closing(sqlite3.connect(config.DATABASE_PATH)) as connection:
        connection.execute(
            "CREATE TRIGGER fail_audit BEFORE INSERT ON audit_log "
            "BEGIN SELECT RAISE(ABORT,'fixture'); END"
        )
    assert local_api.put(BASE + "/profile", json=PROFILE).status_code == 503
    assert local_api.get(BASE + "/profile").json() is None


def test_m3_migration_upgrade_rollback_and_reapply(tmp_path, monkeypatch):
    database = tmp_path / "migration.db"
    monkeypatch.setattr(config, "DATABASE_URL", f"sqlite:///{database.as_posix()}")
    root = Path(__file__).resolve().parents[1]
    settings = Config(str(root / "alembic.ini"))
    settings.set_main_option("script_location", str(root / "migrations"))
    command.upgrade(settings, "e3d05a7868e9")
    with closing(sqlite3.connect(database)) as conn:
        conn.execute("INSERT INTO setting (key,value) VALUES ('mode','keep')")
        conn.commit()
    for revision in ("head", "e3d05a7868e9", "head"):
        if revision == "head":
            command.upgrade(settings, revision)
        else:
            command.downgrade(settings, revision)
        with closing(sqlite3.connect(database)) as conn:
            tables = {
                name
                for (name,) in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
            }
            assert ("profile" in tables) == (revision == "head")
            assert conn.execute("SELECT value FROM setting WHERE key='mode'").fetchone() == (
                "keep",
            )
            assert conn.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
    command.check(settings)
