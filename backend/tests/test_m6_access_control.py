import pytest

BASE = "/api/v1"
pytestmark = pytest.mark.parametrize("local_api", [True], indirect=True)


def ingest(local_api, day):
    response = local_api.post(
        f"{BASE}/intake/text",
        json={
            "title": f"Synthetic deadline {day}",
            "text": f"Biology lab report is due {day} January 2027.",
        },
    )
    assert response.status_code == 201
    return response.json()


def test_candidate_and_conflict_reads_require_local_auth(local_api):
    for path in (f"{BASE}/candidates?status=pending", f"{BASE}/conflicts?status=open"):
        response = local_api.get(path, headers={"X-LifeOS-Token": "invalid-token"})
        assert response.status_code in (401, 403)


def test_ignored_source_candidates_and_conflicts_are_hidden(local_api):
    first = ingest(local_api, "15")
    ingest(local_api, "16")

    candidates = local_api.get(f"{BASE}/candidates", params={"status": "pending"})
    conflicts = local_api.get(f"{BASE}/conflicts", params={"status": "open"})
    assert candidates.status_code == conflicts.status_code == 200
    hidden_ids = {row["id"] for row in candidates.json() if row["source_item_id"] == first["id"]}
    assert hidden_ids
    assert conflicts.json()

    ignored = local_api.post(f"{BASE}/intake/items/{first['id']}/ignore")
    assert ignored.is_success

    candidates = local_api.get(f"{BASE}/candidates", params={"status": "pending"})
    conflicts = local_api.get(f"{BASE}/conflicts", params={"status": "open"})
    assert candidates.status_code == conflicts.status_code == 200
    assert hidden_ids.isdisjoint({row["id"] for row in candidates.json()})
    assert all(
        hidden_ids.isdisjoint(set(row["involved_candidate_ids"])) for row in conflicts.json()
    )
