import pytest
from sqlalchemy import text

from app.db.session import get_db

BASE = "/api/v1"
pytestmark = pytest.mark.parametrize("local_api", [True], indirect=True)


def candidate_id(local_api, title, body):
    response = local_api.post(f"{BASE}/intake/text", json={"title": title, "text": body})
    assert response.status_code == 201
    rows = local_api.get(f"{BASE}/candidates", params={"status": "pending"}).json()
    [candidate] = [row for row in rows if row["source_item_id"] == response.json()["id"]]
    return candidate["id"], response.json()["id"]


def proposal_for(local_api, candidate):
    response = local_api.post(f"{BASE}/candidates/{candidate}/propose")
    assert response.is_success
    return response.json()["id"]


def test_candidate_proposal_approval_creates_one_linked_task_and_audit(local_api):
    candidate, source_item = candidate_id(
        local_api, "Synthetic biology task", "Task: Review biology chapter by 2027-01-15."
    )
    source_candidate = local_api.get(f"{BASE}/candidates/{candidate}").json()
    evidence = source_candidate["evidence_text"]
    proposal = proposal_for(local_api, candidate)

    pending = local_api.get(f"{BASE}/proposals", params={"status": "pending"})
    assert pending.status_code == 200
    assert proposal in {row["id"] for row in pending.json()}
    detail = local_api.get(f"{BASE}/proposals/{proposal}")
    assert detail.status_code == 200
    assert detail.json()["status"] == "pending"
    assert evidence not in str(detail.json()["payload"])

    approved = local_api.post(f"{BASE}/proposals/{proposal}/approve", json={})
    assert approved.is_success
    task_rows = local_api.get(f"{BASE}/tasks")
    assert task_rows.status_code == 200
    [task] = [row for row in task_rows.json() if row["title"] == "Review biology chapter"]
    assert task["created_via"] == "approved_candidate"
    assert task["due_at"] == "2027-01-15T00:00:00+00:00"
    assert task["due_confirmed"] is True
    assert task["source_links"] == [
        {
            "source_item_id": source_item,
            "candidate_id": candidate,
            "locator": source_candidate["locator"],
            "evidence_text": evidence,
        }
    ]

    db = next(local_api.app.dependency_overrides[get_db]())
    [link_count] = db.execute(
        text("SELECT count(*) FROM task_source_link WHERE task_id = :id"), {"id": task["id"]}
    ).one()
    assert link_count == 1
    [linked_source] = db.execute(
        text("SELECT source_item_id FROM task_source_link WHERE task_id = :id"),
        {"id": task["id"]},
    ).one()
    assert linked_source == source_item
    db.close()

    [updated_candidate] = [
        row for row in local_api.get(f"{BASE}/candidates").json() if row["id"] == candidate
    ]
    assert updated_candidate["status"] == "accepted"
    audit = local_api.get(f"{BASE}/audit", params={"limit": 500})
    assert audit.status_code == 200
    applied = [row for row in audit.json() if row["proposal_id"] == proposal]
    assert applied and all("before" in row and "after" in row for row in applied)
    assert any(row["after"] for row in applied)
    assert evidence not in str([(entry["before"], entry["after"]) for entry in applied])


def test_rejection_creates_no_task_and_decisions_cannot_repeat(local_api):
    first, _ = candidate_id(local_api, "Synthetic approved task", "Task: File a report.")
    approved_proposal = proposal_for(local_api, first)
    assert local_api.post(f"{BASE}/proposals/{approved_proposal}/approve", json={}).is_success
    assert (
        local_api.post(f"{BASE}/proposals/{approved_proposal}/approve", json={}).status_code == 409
    )
    before = local_api.get(f"{BASE}/tasks").json()

    second, _ = candidate_id(local_api, "Synthetic rejected task", "Task: Prepare a summary.")
    rejected_proposal = proposal_for(local_api, second)
    rejected = local_api.post(f"{BASE}/proposals/{rejected_proposal}/reject", json={})
    assert rejected.is_success
    assert (
        local_api.post(f"{BASE}/proposals/{rejected_proposal}/reject", json={}).status_code == 409
    )
    assert local_api.get(f"{BASE}/tasks").json() == before


def test_failed_task_insert_rolls_back_approval_atomically(local_api):
    candidate, _ = candidate_id(local_api, "Synthetic atomic task", "Task: Verify atomicity.")
    proposal = proposal_for(local_api, candidate)
    db = next(local_api.app.dependency_overrides[get_db]())
    db.execute(
        text(
            "CREATE TRIGGER reject_test_task BEFORE INSERT ON task "
            "BEGIN SELECT RAISE(ABORT, 'synthetic insert failure'); END"
        )
    )
    db.commit()
    db.close()

    response = local_api.post(f"{BASE}/proposals/{proposal}/approve", json={})
    assert response.status_code >= 400
    assert local_api.get(f"{BASE}/tasks").json() == []

    db = next(local_api.app.dependency_overrides[get_db]())
    [candidate_status] = db.execute(
        text("SELECT status FROM candidate WHERE id = :id"), {"id": candidate}
    ).one()
    [proposal_status] = db.execute(
        text("SELECT status FROM proposal WHERE id = :id"), {"id": proposal}
    ).one()
    [link_count] = db.execute(text("SELECT count(*) FROM task_source_link")).one()
    assert candidate_status == "pending"
    assert proposal_status == "pending"
    assert link_count == 0
    db.close()
