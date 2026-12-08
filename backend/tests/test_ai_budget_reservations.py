from concurrent.futures import ThreadPoolExecutor
from threading import Event

from pydantic import BaseModel
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.ai import AIResult, gateway
from app.db.base import Base
from app.db.models import AICallLog, Setting, Source


class ApprovedResponse(BaseModel):
    ok: bool


def test_configured_gemini_price_matches_standard_paid_rate():
    assert gateway.MODEL_PRICING["gemini-2.5-flash"] == (3, 25)


class Provider:
    def __init__(self, result=None, entered=None, release=None, fail=False, crash=False):
        self.result = result or AIResult(True, text='{"ok":true}', input_tokens=1, output_tokens=1)
        self.entered = entered
        self.release = release
        self.fail = fail
        self.crash = crash
        self.calls = 0

    def complete(self, prompt, **kwargs):
        self.calls += 1
        if self.entered:
            self.entered.set()
        if self.release:
            assert self.release.wait(5)
        if self.crash:
            raise KeyboardInterrupt
        if self.fail:
            raise TimeoutError
        return self.result


def setup_db(path):
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(engine)
    with Session(engine) as db:
        source = Source(type="pasted", display_name="synthetic", allow_external_ai=True)
        db.add_all([source, Setting(key="ai_mode", value="external_optional")])
        db.commit()
        source_id = source.id
    return engine, source_id


def invoke(engine, source_id, provider):
    with Session(engine) as db:
        return gateway.run(
            db,
            provider,
            source_id=source_id,
            prompt="synthetic",
            daily_call_budget=10,
            daily_cost_budget_usd=0.05,
            response_schema=ApprovedResponse,
        )


def test_empty_pricing_blocks_external_request(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {})
    engine, source_id = setup_db(tmp_path / "empty.db")
    provider = Provider()
    result = invoke(engine, source_id, provider)
    assert not result.available and provider.calls == 0
    engine.dispose()


def test_rejected_request_and_concurrent_reservations_never_call_provider(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {"gemini-2.5-flash": (30, 250)})
    engine, source_id = setup_db(tmp_path / "concurrent.db")
    entered, release = Event(), Event()
    first_provider, rejected_provider = Provider(entered=entered, release=release), Provider()
    with ThreadPoolExecutor(1) as pool:
        first = pool.submit(invoke, engine, source_id, first_provider)
        assert entered.wait(5)
        rejected = invoke(engine, source_id, rejected_provider)
        release.set()
        accepted = first.result(timeout=5)
    assert accepted.available and not rejected.available
    assert first_provider.calls == 1 and rejected_provider.calls == 0
    engine.dispose()


def test_actual_usage_reconciles_reserved_cost(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {"gemini-2.5-flash": (30, 250)})
    engine, source_id = setup_db(tmp_path / "reconcile.db")
    result = invoke(
        engine,
        source_id,
        Provider(AIResult(True, text='{"ok":true}', input_tokens=10, output_tokens=20)),
    )
    with Session(engine) as db:
        log = db.scalar(select(AICallLog))
        assert result.available
        assert log.cost_usd == log.reserved_cost_microusd / 1_000_000
        assert log.reserved_cost_microusd == 530
    engine.dispose()


def test_uncertain_failure_and_crash_recovery_keep_reservation(monkeypatch, tmp_path):
    monkeypatch.setattr(gateway, "MODEL_PRICING", {"gemini-2.5-flash": (30, 250)})
    engine, source_id = setup_db(tmp_path / "failure.db")
    assert not invoke(engine, source_id, Provider(fail=True)).available
    with Session(engine) as db:
        log = db.scalar(select(AICallLog))
        assert log.status == "failed" and log.error_code == "provider_error"
        reserved = log.reserved_cost_microusd
        assert reserved > 0
        assert not gateway.run(
            db,
            Provider(),
            source_id=source_id,
            prompt="synthetic",
            daily_call_budget=10,
            daily_cost_budget_usd=reserved / 1_000_000,
            response_schema=ApprovedResponse,
        ).available
    engine.dispose()

    engine, source_id = setup_db(tmp_path / "crash.db")
    with Session(engine) as db:
        try:
            gateway.run(
                db,
                Provider(crash=True),
                source_id=source_id,
                prompt="synthetic",
                daily_call_budget=10,
                daily_cost_budget_usd=0.05,
                response_schema=ApprovedResponse,
            )
            raise AssertionError("simulated interruption must escape provider boundary")
        except KeyboardInterrupt:
            pass
    with Session(engine) as db:
        log = db.scalar(select(AICallLog))
        assert log.status == "reserved" and log.reserved_cost_microusd > 0
        assert not gateway.run(
            db,
            Provider(),
            source_id=source_id,
            prompt="synthetic",
            daily_call_budget=10,
            daily_cost_budget_usd=0.05,
            response_schema=ApprovedResponse,
        ).available
    engine.dispose()
