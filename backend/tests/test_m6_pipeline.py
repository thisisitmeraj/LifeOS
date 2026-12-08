"""M6 intake-to-candidate integration checks."""

import pytest
from sqlalchemy import select

from app.ai import AIResult
from app.ai.gemini import GeminiProvider
from app.db.models import AICallLog, Candidate, ExtractionRun, Setting, Source

BASE = "/api/v1"
pytestmark = pytest.mark.parametrize("local_api", [True], indirect=True)


def test_intake_creates_evidence_linked_pending_candidate(local_api):
    created = local_api.post(
        f"{BASE}/intake/text",
        json={
            "title": "Synthetic assignment",
            "text": "Biology lab report is due 15 January 2027.",
        },
    )
    assert created.status_code == 201
    item = created.json()
    assert item["allow_external_ai"] is False

    candidates = local_api.get(f"{BASE}/candidates", params={"status": "pending"})
    assert candidates.status_code == 200
    [candidate] = candidates.json()
    assert candidate["source_item_id"] == item["id"]
    assert candidate["status"] == "pending"
    assert candidate["payload"]["due_at"].startswith("2027-01-15")
    assert candidate["evidence_text"] in "Biology lab report is due 15 January 2027."
    assert candidate["locator"] == {"kind": "lines", "start": 1, "end": 1}


def test_conflicting_deadlines_are_visible_and_never_auto_resolved(local_api):
    for day in ("15", "16"):
        response = local_api.post(
            f"{BASE}/intake/text",
            json={
                "title": f"Synthetic assignment {day}",
                "text": f"Biology lab report is due {day} January 2027.",
            },
        )
        assert response.status_code == 201

    conflicts = local_api.get(f"{BASE}/conflicts")
    assert conflicts.status_code == 200
    [conflict] = conflicts.json()
    assert conflict["type"] == "deadline_mismatch"
    assert conflict["status"] == "open"
    assert len(conflict["involved_candidate_ids"]) == 2
    assert len(conflict["involved_candidates"]) == 2


def test_duplicate_tasks_are_flagged_for_review(local_api):
    for context in ("first source", "second source"):
        response = local_api.post(
            f"{BASE}/intake/text",
            json={
                "title": f"Synthetic {context}",
                "text": f"Biology lab report is due 15 January 2027.\nContext: {context}.",
            },
        )
        assert response.status_code == 201

    conflicts = local_api.get(f"{BASE}/conflicts")
    assert conflicts.status_code == 200
    [conflict] = conflicts.json()
    assert conflict["type"] == "duplicate_suspect"
    assert conflict["status"] == "open"
    assert len(conflict["involved_candidates"]) == 2
    assert all(row["evidence_text"] for row in conflict["involved_candidates"])


def test_reprocessing_replaces_pending_candidate_for_same_source(local_api):
    created = local_api.post(
        f"{BASE}/intake/text",
        json={"title": "Synthetic task", "text": "Task: Submit report by 2027-01-15."},
    ).json()
    first = local_api.get(f"{BASE}/candidates", params={"status": "pending"}).json()
    assert len(first) == 1

    response = local_api.post(f"{BASE}/intake/items/{created['id']}/reprocess")
    assert response.status_code == 200
    current = local_api.get(f"{BASE}/candidates", params={"status": "pending"}).json()
    superseded = local_api.get(f"{BASE}/candidates", params={"status": "superseded"}).json()
    assert [row["id"] for row in current] != [row["id"] for row in first]
    assert [row["id"] for row in superseded] == [first[0]["id"]]


def test_explicitly_permitted_ai_structuring_uses_mocked_gateway(local_api, monkeypatch):
    from app.db.session import get_db

    # Create the local source before granting synthetic consent for this fixture.
    local_api.post(
        f"{BASE}/intake/text", json={"title": "Setup", "text": "Synthetic setup text."}
    ).raise_for_status()
    db = next(local_api.app.dependency_overrides[get_db]())
    source = db.scalar(select(Source).where(Source.type == "pasted"))
    source.allow_external_ai = True
    db.add_all(
        [
            Setting(key="ai_mode", value="external_optional"),
            Setting(key="ai_daily_call_budget", value="10"),
            Setting(key="ai_daily_cost_budget_usd", value="1"),
        ]
    )
    db.commit()
    db.close()

    def complete(_self, _prompt, **_kwargs):
        return AIResult(
            True,
            text=(
                '{"candidates":[{"type":"task","title":"Read chapter 7",'
                '"description":null,"evidence_text":"Read Chapter 7 for biology."},'
                '{"type":"task","title":"Read the biology chapter",'
                '"description":null,"evidence_text":"Read Chapter 7 for biology."}]}'
            ),
            input_tokens=12,
            output_tokens=8,
        )

    monkeypatch.setattr(GeminiProvider, "complete", complete)
    imported = local_api.post(
        f"{BASE}/intake/text",
        json={"title": "Synthetic assignment", "text": "Read Chapter 7 for biology."},
    )
    assert imported.status_code == 201
    db = next(local_api.app.dependency_overrides[get_db]())
    candidates = list(
        db.scalars(select(Candidate).where(Candidate.source_item_id == imported.json()["id"]))
    )
    assert len(candidates) == 1
    candidate = candidates[0]
    assert candidate.payload["extracted_by"] == "external_ai"
    assert candidate.evidence_text == "Read Chapter 7 for biology."
    run = db.get(ExtractionRun, candidate.extraction_run_id)
    assert run.ai_provider == "gemini" and run.model == "gemini-2.5-flash"
    assert db.scalar(select(AICallLog)).status == "success"
    db.close()
