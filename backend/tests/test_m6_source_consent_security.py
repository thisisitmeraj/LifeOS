import pytest
from sqlalchemy import select

from app.ai import AIResult
from app.ai.gemini import GeminiProvider
from app.db.models import AICallLog, AuditLog, Candidate, Source
from app.db.session import get_db

BASE = "/api/v1"
pytestmark = pytest.mark.parametrize("local_api", [True], indirect=True)


def test_external_extraction_requires_source_consent_and_global_opt_in(local_api, monkeypatch):
    raw_text = "Synthetic confidential source phrase for consent checks."
    created = local_api.post(
        f"{BASE}/intake/text", json={"title": "Synthetic source", "text": raw_text}
    )
    assert created.status_code == 201
    item = created.json()
    assert item["allow_external_ai"] is False

    db = next(local_api.app.dependency_overrides[get_db]())
    source = db.scalar(select(Source).where(Source.type == "pasted"))
    source_id = source.id
    assert source.allow_external_ai is False
    db.close()

    calls = []

    def complete(_self, prompt, **_kwargs):
        calls.append(prompt)
        return AIResult(
            True,
            text=(
                '{"candidates":[{"type":"task","title":"Review source",'
                '"description":null,"evidence_text":"Synthetic confidential source phrase '
                'for consent checks."}]}'
            ),
            input_tokens=12,
            output_tokens=8,
        )

    monkeypatch.setattr(GeminiProvider, "complete", complete)
    settings = {
        "ai_mode": "external_optional",
        "ai_daily_call_budget": 10,
        "ai_daily_cost_budget_usd": 1,
    }
    assert local_api.put(f"{BASE}/settings/ai", json=settings).status_code == 200
    permission = f"{BASE}/settings/ai/sources/{source_id}/permission"

    granted = local_api.put(permission, json={"allow_external_ai": True})
    assert granted.status_code == 200
    assert local_api.post(f"{BASE}/intake/items/{item['id']}/reprocess").status_code == 200
    assert len(calls) == 1

    db = next(local_api.app.dependency_overrides[get_db]())
    logs = list(db.scalars(select(AICallLog)))
    candidates = list(db.scalars(select(Candidate).where(Candidate.source_item_id == item["id"])))
    assert len(logs) == 1 and logs[0].status == "success"
    assert logs[0].source_id == source_id
    assert any(row.payload["extracted_by"] == "external_ai" for row in candidates)
    assert raw_text not in str(logs)
    db.close()

    revoked = local_api.put(permission, json={"allow_external_ai": False})
    assert revoked.status_code == 200
    assert local_api.post(f"{BASE}/intake/items/{item['id']}/reprocess").status_code == 200
    assert len(calls) == 1

    assert local_api.put(permission, json={"allow_external_ai": True}).status_code == 200
    rules_only = settings | {"ai_mode": "rules_only"}
    assert local_api.put(f"{BASE}/settings/ai", json=rules_only).status_code == 200
    assert local_api.post(f"{BASE}/intake/items/{item['id']}/reprocess").status_code == 200
    assert len(calls) == 1

    db = next(local_api.app.dependency_overrides[get_db]())
    audit = list(db.scalars(select(AuditLog)))
    assert raw_text not in str(audit)
    assert raw_text not in str(logs)
    db.close()
