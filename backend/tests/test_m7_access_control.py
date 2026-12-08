import pytest
from sqlalchemy import text

from app.db.models import Candidate
from app.db.session import get_db

BASE = "/api/v1"
pytestmark = pytest.mark.parametrize("local_api", [True], indirect=True)


def make_candidate(local_api, title="Synthetic gated task"):
    response = local_api.post(
        f"{BASE}/intake/text", json={"title": title, "text": "Task: Review the notes."}
    )
    assert response.status_code == 201
    source_id = response.json()["id"]
    [candidate] = [
        row
        for row in local_api.get(f"{BASE}/candidates", params={"status": "pending"}).json()
        if row["source_item_id"] == source_id
    ]
    return candidate["id"], source_id


def test_proposal_and_task_routes_require_local_auth(local_api):
    candidate, _ = make_candidate(local_api)
    paths = (
        f"{BASE}/candidates/{candidate}/propose",
        f"{BASE}/proposals?status=pending",
        f"{BASE}/proposals/1/approve",
        f"{BASE}/tasks",
    )
    for path in paths:
        response = local_api.post(path, headers={"X-LifeOS-Token": "invalid-token"})
        if path.endswith("?status=pending"):
            response = local_api.get(path, headers={"X-LifeOS-Token": "invalid-token"})
        assert response.status_code in (401, 403)


@pytest.mark.parametrize("source_status", ["ignored", "new"])
def test_candidates_from_ignored_or_unprocessed_sources_cannot_be_proposed(
    local_api, source_status
):
    candidate, source_item = make_candidate(local_api)
    db = next(local_api.app.dependency_overrides[get_db]())
    db.execute(
        text("UPDATE source_item SET status = :status WHERE id = :id"),
        {"status": source_status, "id": source_item},
    )
    db.commit()
    db.close()

    pending = local_api.get(f"{BASE}/proposals", params={"status": "pending"})
    assert pending.status_code == 200
    response = local_api.post(f"{BASE}/candidates/{candidate}/propose")
    assert response.status_code in (404, 409, 422)
    assert pending.json() == []


def test_client_cannot_tamper_with_proposal_payload(local_api):
    candidate, _ = make_candidate(local_api)
    tampered = local_api.post(
        f"{BASE}/candidates/{candidate}/propose",
        json={"payload": {"title": "Injected replacement task"}},
    )
    assert tampered.status_code == 422
    assert local_api.get(f"{BASE}/proposals", params={"status": "pending"}).json() == []

    created = local_api.post(f"{BASE}/candidates/{candidate}/propose")
    assert created.is_success
    proposal = created.json()["id"]
    tampered_approval = local_api.post(
        f"{BASE}/proposals/{proposal}/approve",
        json={"payload": {"title": "Injected replacement task"}},
    )
    assert tampered_approval.status_code == 422
    assert local_api.get(f"{BASE}/proposals/{proposal}").json()["status"] == "pending"


def test_candidate_date_must_match_its_literal_evidence_before_proposing(local_api):
    response = local_api.post(
        f"{BASE}/intake/text",
        json={
            "title": "Synthetic date evidence",
            "text": "Task: Review the notes by 2027-01-15.",
        },
    )
    assert response.status_code == 201
    item_id = response.json()["id"]
    [row] = [
        row
        for row in local_api.get(f"{BASE}/candidates", params={"status": "pending"}).json()
        if row["source_item_id"] == item_id
    ]

    db = next(local_api.app.dependency_overrides[get_db]())
    candidate = db.get(Candidate, row["id"])
    candidate.payload = candidate.payload | {"due_at": "2027-01-16"}
    db.commit()
    db.close()

    proposed = local_api.post(f"{BASE}/candidates/{row['id']}/propose")
    assert proposed.status_code == 422
    assert local_api.get(f"{BASE}/proposals", params={"status": "pending"}).json() == []
    assert local_api.get(f"{BASE}/tasks").json() == []


def test_owner_task_create_is_audited_and_cannot_forge_automation_origin(local_api):
    forged = local_api.post(
        f"{BASE}/tasks",
        json={"title": "Synthetic forged task", "created_via": "assistant"},
    )
    assert forged.status_code == 422
    assert local_api.get(f"{BASE}/tasks").json() == []

    created = local_api.post(f"{BASE}/tasks", json={"title": "Synthetic owner task"})
    assert created.status_code in (200, 201)
    task_id = created.json()["id"]
    audit = local_api.get(f"{BASE}/audit", params={"entity": "task", "limit": 500})
    assert audit.status_code == 200
    entries = [row for row in audit.json() if row["entity_id"] == task_id]
    assert entries
    assert any(row["before"] is None and row["after"] for row in entries)
