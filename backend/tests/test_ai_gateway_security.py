from pydantic import BaseModel
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai import AIResult
from app.ai.gateway import run
from app.db.base import Base
from app.db.models import AICallLog, Setting, Source


class ApprovedResponse(BaseModel):
    ok: bool


class FakeProvider:
    def __init__(self):
        self.prompts = []

    def complete(self, prompt, **kwargs):
        self.prompts.append(prompt)
        return AIResult(True, text='{"ok":true}', input_tokens=10, output_tokens=5)


def test_gateway_requires_both_permissions_and_logs_only_redacted_metadata():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        source = Source(type="pasted", display_name="synthetic", allow_external_ai=False)
        db.add_all([source, Setting(key="ai_mode", value="external_optional")])
        db.commit()
        provider = FakeProvider()
        run(
            db,
            provider,
            source_id=source.id,
            prompt="email me test@example.com",
            daily_call_budget=3,
            daily_cost_budget_usd=1,
            response_schema=ApprovedResponse,
        )
        assert provider.prompts == []
        source.allow_external_ai = True
        db.commit()
        run(
            db,
            provider,
            source_id=source.id,
            prompt="email me test@example.com",
            daily_call_budget=3,
            daily_cost_budget_usd=1,
            response_schema=ApprovedResponse,
        )
        assert provider.prompts == ["email me [REDACTED_EMAIL]"]
        log = db.scalar(select(AICallLog))
        assert log.status == "success"
        assert log.input_tokens == 10 and log.output_tokens == 5
        assert "test@example.com" not in str(log.__dict__)
    engine.dispose()


def test_gateway_defaults_to_rules_only_and_enforces_daily_budget():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        source = Source(type="pasted", display_name="synthetic", allow_external_ai=True)
        db.add(source)
        db.commit()
        provider = FakeProvider()
        assert not run(db, provider, source_id=source.id, prompt="private").available
        assert provider.prompts == []
        db.add(Setting(key="ai_mode", value="external_optional"))
        db.add(AICallLog(provider="fake", model="fake", source_id=source.id, status="success"))
        db.commit()
        result = run(
            db,
            provider,
            source_id=source.id,
            prompt="private",
            daily_call_budget=1,
            daily_cost_budget_usd=1,
            response_schema=ApprovedResponse,
        )
        assert result.reason
        assert provider.prompts == []
    engine.dispose()
