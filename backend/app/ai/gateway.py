"""Permission, schema, and budget boundary for optional external providers."""

import json
import re
from datetime import UTC, datetime
from time import sleep

from pydantic import BaseModel, ValidationError
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.ai import AIProvider, AIResult, RulesOnlyProvider
from app.db.models import AICallLog, Setting, Source

# Rates use tenths of a micro-USD per token: 3 input and 25 output = $0.30/$2.50 per million.
MODEL_PRICING = {"gemini-2.5-flash": (3, 25)}
MAX_INPUT_CHARS = 8000
MAX_OUTPUT_TOKENS = 1024
MAX_ATTEMPTS = 2
RETRY_DELAY_SECONDS = 1


def redact(text: str) -> str:
    text = re.sub(
        r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", "[REDACTED_EMAIL]", text, flags=re.I
    )
    return re.sub(r"(?<!\w)(?:\+?\d[\d .()-]{7,}\d)(?!\w)", "[REDACTED_PHONE]", text)


def run(
    db: Session,
    provider: AIProvider,
    *,
    source_id: int,
    prompt: str,
    daily_call_budget: int = 0,
    daily_cost_budget_usd: float = 0,
    model: str = "gemini-2.5-flash",
    response_schema: type[BaseModel] | None = None,
) -> AIResult:
    mode = db.scalar(select(Setting.value).where(Setting.key == "ai_mode")) or "rules_only"
    source = db.get(Source, source_id)
    if mode != "external_optional" or source is None or not source.allow_external_ai:
        return RulesOnlyProvider().complete(prompt)
    if (
        response_schema is None
        or not isinstance(response_schema, type)
        or not issubclass(response_schema, BaseModel)
    ):
        return AIResult(False, reason="An approved response schema is required")
    prices = MODEL_PRICING.get(model)
    if prices is None or daily_call_budget <= 0 or daily_cost_budget_usd <= 0:
        return AIResult(available=False, reason="AI daily budget unavailable")
    if len(prompt) > MAX_INPUT_CHARS:
        return AIResult(available=False, reason="AI input exceeds the configured bound")

    schema_json = json.dumps(response_schema.model_json_schema(), separators=(",", ":"))
    input_bound = len(prompt.encode("utf-8")) + len(schema_json.encode("utf-8")) + 64
    reserve = (input_bound * prices[0] + MAX_OUTPUT_TOKENS * prices[1] + 9) // 10
    budget = int(daily_cost_budget_usd * 1_000_000)
    today = datetime.now(UTC).date().isoformat()

    for attempt in range(MAX_ATTEMPTS):
        try:
            db.execute(text("BEGIN IMMEDIATE"))
            db.expire_all()
            mode = db.scalar(select(Setting.value).where(Setting.key == "ai_mode")) or "rules_only"
            source = db.get(Source, source_id)
            if mode != "external_optional" or source is None or not source.allow_external_ai:
                db.rollback()
                if attempt == 0:
                    return RulesOnlyProvider().complete(prompt)
                return AIResult(False, reason="AI retry blocked by permissions")
            rows = db.scalars(
                select(AICallLog).where(AICallLog.timestamp >= today + " 00:00:00")
            ).all()
            spent = sum(row.reserved_cost_microusd for row in rows)
            if len(rows) >= daily_call_budget or spent >= budget or spent + reserve > budget:
                db.rollback()
                return AIResult(False, reason="AI daily budget unavailable")
            reservation = AICallLog(
                provider=type(provider).__name__,
                model=model,
                source_id=source.id,
                status="reserved",
                reserved_cost_microusd=reserve,
            )
            db.add(reservation)
            db.commit()
        except Exception:
            db.rollback()
            return AIResult(False, reason="AI budget reservation unavailable")

        try:
            result = provider.complete(
                redact(prompt), response_schema=response_schema, max_output_tokens=MAX_OUTPUT_TOKENS
            )
        except Exception:
            result = AIResult(False, reason="AI provider unavailable")

        has_usage = (
            isinstance(result.input_tokens, int)
            and not isinstance(result.input_tokens, bool)
            and result.input_tokens >= 0
            and isinstance(result.output_tokens, int)
            and not isinstance(result.output_tokens, bool)
            and result.output_tokens >= 0
        )
        error_code = "provider_error"
        retry = result.retryable
        actual = None

        if result.available and not has_usage:
            result = AIResult(
                False,
                reason="Provider usage unavailable; cost budget cannot be enforced",
            )
            retry = False
            error_code = "usage_unavailable"
        elif result.available:
            try:
                response_schema.model_validate_json(result.text or "")
            except ValidationError as exc:
                error_code = (
                    "invalid_json"
                    if any(error["type"] == "json_invalid" for error in exc.errors())
                    else "schema_validation"
                )
                result = AIResult(
                    False,
                    reason="AI response did not match the approved schema",
                    input_tokens=result.input_tokens,
                    output_tokens=result.output_tokens,
                    retryable=True,
                )
                retry = True
            else:
                actual = (
                    result.input_tokens * prices[0] + result.output_tokens * prices[1] + 9
                ) // 10
                reservation.reserved_cost_microusd = actual
                reservation.input_tokens = result.input_tokens
                reservation.output_tokens = result.output_tokens
                reservation.cost_usd = actual / 1_000_000
                reservation.status = "success"
                db.commit()
                return result

        if error_code in {"invalid_json", "schema_validation"}:
            actual = (result.input_tokens * prices[0] + result.output_tokens * prices[1] + 9) // 10
            reservation.reserved_cost_microusd = actual
            reservation.input_tokens = result.input_tokens
            reservation.output_tokens = result.output_tokens
            reservation.cost_usd = actual / 1_000_000
        elif result.retryable:
            error_code = "provider_unavailable"
        elif not has_usage:
            error_code = (
                "usage_unavailable"
                if result.reason and "usage" in result.reason.lower()
                else "provider_error"
            )

        reservation.status = "failed"
        reservation.error_code = error_code
        db.commit()
        if retry and attempt + 1 < MAX_ATTEMPTS:
            sleep(RETRY_DELAY_SECONDS)
            continue
        return result

    return AIResult(False, reason="AI provider unavailable")
