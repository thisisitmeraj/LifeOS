from pydantic import BaseModel, ConfigDict
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai import AIResult, gateway
from app.db.base import Base
from app.db.models import AICallLog, Setting, Source


class ApprovedAnswer(BaseModel):
    model_config = ConfigDict(extra="forbid")
    answer: str


class SequenceProvider:
    def __init__(self, *results, on_first=None):
        self.results = list(results)
        self.on_first = on_first
        self.calls = []

    def complete(self, prompt, **kwargs):
        self.calls.append((prompt, kwargs))
        if len(self.calls) == 1 and self.on_first:
            self.on_first()
        return self.results.pop(0)


def setup_db(path):
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        source = Source(type="pasted", display_name="synthetic", allow_external_ai=True)
        db.add_all([source, Setting(key="ai_mode", value="external_optional")])
        db.commit()
        source_id = source.id
    return engine, source_id


def call(db, provider, source_id, budget=0.05):
    return gateway.run(
        db,
        provider,
        source_id=source_id,
        prompt="synthetic",
        response_schema=ApprovedAnswer,
        daily_call_budget=10,
        daily_cost_budget_usd=budget,
    )


def test_schema_invalid_json_is_retried_once_and_each_attempt_is_logged(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {"gemini-2.5-flash": (3, 25)})
    monkeypatch.setattr(gateway, "sleep", lambda _: None)
    engine, source_id = setup_db(tmp_path / "invalid-then-valid.db")
    provider = SequenceProvider(
        AIResult(True, text="not json", input_tokens=10, output_tokens=5),
        AIResult(True, text='{"answer":"ok"}', input_tokens=12, output_tokens=6),
    )
    with Session(engine) as db:
        assert not gateway.run(
            db,
            provider,
            source_id=source_id,
            prompt="synthetic",
            daily_call_budget=10,
            daily_cost_budget_usd=0.05,
        ).available
        assert provider.calls == []
        db.rollback()
        result = call(db, provider, source_id)
        rows = db.scalars(select(AICallLog).order_by(AICallLog.id)).all()
        assert result.available and result.text == '{"answer":"ok"}'
        assert len(provider.calls) == len(rows) == 2
        assert [row.status for row in rows] == ["failed", "success"]
        assert rows[0].error_code == "invalid_json"
        assert rows[0].reserved_cost_microusd == 16
        assert rows[1].reserved_cost_microusd == 19
        assert all(kwargs["response_schema"] is ApprovedAnswer for _, kwargs in provider.calls)
    engine.dispose()


def test_invalid_schema_response_is_rejected_after_bounded_retry(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {"gemini-2.5-flash": (3, 25)})
    monkeypatch.setattr(gateway, "sleep", lambda _: None)
    engine, source_id = setup_db(tmp_path / "invalid-twice.db")
    provider = SequenceProvider(
        AIResult(True, text="not json", input_tokens=10, output_tokens=5),
        AIResult(True, text='{"answer":42}', input_tokens=10, output_tokens=5),
    )
    with Session(engine) as db:
        result = call(db, provider, source_id)
        rows = db.scalars(select(AICallLog).order_by(AICallLog.id)).all()
        assert not result.available and result.text is None
        assert len(provider.calls) == len(rows) == 2
        assert [row.error_code for row in rows] == ["invalid_json", "schema_validation"]
    engine.dispose()


def test_explicit_503_retry_reserves_each_attempt_and_stops_at_budget(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {"gemini-2.5-flash": (3, 25)})
    monkeypatch.setattr(gateway, "sleep", lambda _: None)
    engine, source_id = setup_db(tmp_path / "retry-budget.db")
    provider = SequenceProvider(
        AIResult(False, reason="temporarily unavailable", retryable=True),
        AIResult(True, text='{"answer":"ok"}', input_tokens=1, output_tokens=1),
    )
    with Session(engine) as db:
        result = gateway.run(
            db,
            provider,
            source_id=source_id,
            prompt="x",
            response_schema=ApprovedAnswer,
            daily_call_budget=10,
            daily_cost_budget_usd=0.003,
        )
        row = db.scalar(select(AICallLog))
        assert not result.available
        assert len(provider.calls) == 1
        assert row.status == "failed" and row.reserved_cost_microusd > 2561
    engine.dispose()

    engine, source_id = setup_db(tmp_path / "retry-allowed.db")
    provider = SequenceProvider(
        AIResult(False, reason="temporarily unavailable", retryable=True),
        AIResult(True, text='{"answer":"ok"}', input_tokens=1, output_tokens=1),
    )
    with Session(engine) as db:
        result = gateway.run(
            db,
            provider,
            source_id=source_id,
            prompt="x",
            response_schema=ApprovedAnswer,
            daily_call_budget=10,
            daily_cost_budget_usd=0.01,
        )
        rows = db.scalars(select(AICallLog).order_by(AICallLog.id)).all()
        assert result.available and len(provider.calls) == 2
        assert [row.status for row in rows] == ["failed", "success"]
        assert rows[0].reserved_cost_microusd > rows[1].reserved_cost_microusd
    engine.dispose()


def test_permission_is_rechecked_before_retry(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {"gemini-2.5-flash": (3, 25)})
    monkeypatch.setattr(gateway, "sleep", lambda _: None)
    engine, source_id = setup_db(tmp_path / "permission-retry.db")

    def revoke():
        with Session(engine) as db:
            db.get(Source, source_id).allow_external_ai = False
            db.commit()

    provider = SequenceProvider(
        AIResult(False, reason="temporarily unavailable", retryable=True), on_first=revoke
    )
    with Session(engine) as db:
        result = call(db, provider, source_id)
        assert not result.available and len(provider.calls) == 1
    engine.dispose()


def test_uncertain_timeout_is_not_retried(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {"gemini-2.5-flash": (3, 25)})
    engine, source_id = setup_db(tmp_path / "timeout.db")
    provider = SequenceProvider(AIResult(False, reason="provider timeout"))
    with Session(engine) as db:
        result = call(db, provider, source_id)
        row = db.scalar(select(AICallLog))
        assert not result.available and len(provider.calls) == 1
        assert row.status == "failed" and row.reserved_cost_microusd > 2561
    engine.dispose()
