from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select

from app import secrets
from app.api.system import Database
from app.db.models import Setting, Source
from app.services.audit import write_audit_entry

router = APIRouter(prefix="/api/v1/settings/ai")
GEMINI_KEY = "gemini-api-key"
DEFAULTS = {"ai_mode": "rules_only", "ai_daily_call_budget": "0", "ai_daily_cost_budget_usd": "0"}


class AISettings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ai_mode: Literal["rules_only", "external_optional"] = "rules_only"
    ai_daily_call_budget: int = Field(ge=0, le=10000)
    ai_daily_cost_budget_usd: float = Field(ge=0, le=1000)


class SecretForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    value: str = Field(min_length=1, max_length=512, pattern=r"^\S+$")


class SourcePermission(BaseModel):
    model_config = ConfigDict(extra="forbid")
    allow_external_ai: bool


@router.get("")
def read_settings(db: Database) -> dict:
    values = dict(DEFAULTS)
    values.update(
        {row.key: row.value for row in db.scalars(select(Setting)) if row.key in DEFAULTS}
    )
    try:
        configured = bool(secrets.get_secret(GEMINI_KEY))
    except Exception:
        configured = False
    return {
        "ai_mode": values["ai_mode"],
        "ai_daily_call_budget": int(values["ai_daily_call_budget"]),
        "ai_daily_cost_budget_usd": float(values["ai_daily_cost_budget_usd"]),
        "gemini_key_configured": configured,
    }


@router.put("")
def update_settings(form: AISettings, db: Database) -> dict:
    values = form.model_dump()
    for key, value in values.items():
        row = db.scalar(select(Setting).where(Setting.key == key))
        if row is None:
            db.add(Setting(key=key, value=str(value)))
        else:
            row.value = str(value)
    db.commit()
    return read_settings(db)


@router.put("/gemini-key", status_code=204)
def save_gemini_key(form: SecretForm) -> None:
    try:
        secrets.set_secret(GEMINI_KEY, form.value)
    except Exception:
        raise HTTPException(503, "Could not store the Gemini credential securely.") from None


@router.delete("/gemini-key", status_code=204)
def delete_gemini_key() -> None:
    try:
        secrets.delete_secret(GEMINI_KEY)
    except Exception:
        raise HTTPException(503, "Could not remove the Gemini credential securely.") from None


@router.put("/sources/{source_id}/permission")
def set_source_permission(
    source_id: Annotated[int, Path(gt=0, le=2**63 - 1)],
    form: SourcePermission,
    db: Database,
) -> dict[str, int | bool]:
    source = db.get(Source, source_id)
    if source is None:
        raise HTTPException(404, "Source not found.")
    previous = source.allow_external_ai
    source.allow_external_ai = form.allow_external_ai
    write_audit_entry(
        db,
        actor="user",
        action="source_external_ai_permission",
        entity_type="source",
        entity_id=source.id,
        before={"allow_external_ai": previous},
        after={"allow_external_ai": source.allow_external_ai},
    )
    db.commit()
    return {"source_id": source.id, "allow_external_ai": source.allow_external_ai}
