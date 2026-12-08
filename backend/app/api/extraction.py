from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, select

from app.api.system import Database
from app.db.models import Candidate, Conflict, SourceItem
from app.services import extraction
from app.services.audit import write_audit_entry

router = APIRouter(prefix="/api/v1")
RowId = Annotated[int, Path(gt=0, le=2**63 - 1)]


def candidate_result(db, candidate: Candidate) -> dict:
    item = db.scalar(
        select(SourceItem).where(
            SourceItem.id == candidate.source_item_id, SourceItem.status == "processed"
        )
    )
    if item is None:
        raise HTTPException(404, "Candidate not found.")
    return {
        "id": candidate.id,
        "type": candidate.type,
        "payload": candidate.payload,
        "evidence_text": candidate.evidence_text,
        "locator": candidate.locator,
        "confidence": candidate.confidence,
        "status": candidate.status,
        "source_item_id": candidate.source_item_id,
        "source_title": item.title,
    }


def conflict_result(db, conflict: Conflict) -> dict:
    rows = db.execute(
        select(Candidate, SourceItem.title)
        .join(SourceItem, Candidate.source_item_id == SourceItem.id)
        .where(Candidate.id.in_(conflict.candidate_ids), SourceItem.status == "processed")
    ).all()
    candidates = {candidate.id: (candidate, title) for candidate, title in rows}
    return {
        "id": conflict.id,
        "involved_candidate_ids": conflict.candidate_ids,
        "involved_candidates": [
            {
                "id": candidates[candidate_id][0].id,
                "payload": candidates[candidate_id][0].payload,
                "evidence_text": candidates[candidate_id][0].evidence_text,
                "locator": candidates[candidate_id][0].locator,
                "source_item_id": candidates[candidate_id][0].source_item_id,
                "source_title": candidates[candidate_id][1],
            }
            for candidate_id in conflict.candidate_ids
        ],
        "type": conflict.type,
        "description": conflict.description,
        "status": conflict.status,
        "resolution_note": conflict.resolution_note,
    }


@router.get("/candidates")
def list_candidates(
    db: Database,
    status: Literal["pending", "accepted", "rejected", "merged", "superseded"] | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[dict]:
    query = (
        select(Candidate)
        .join(SourceItem, Candidate.source_item_id == SourceItem.id)
        .where(SourceItem.status == "processed")
        .order_by(Candidate.id.desc())
        .limit(limit)
    )
    if status is not None:
        query = query.where(Candidate.status == status)
    return [candidate_result(db, row) for row in db.scalars(query)]


@router.get("/candidates/{candidate_id}")
def get_candidate(candidate_id: RowId, db: Database) -> dict:
    return candidate_result(db, extraction.get_candidate(db, candidate_id))


@router.post("/candidates/{candidate_id}/reject")
def reject_candidate(candidate_id: RowId, db: Database) -> dict:
    candidate = extraction.get_candidate(db, candidate_id)
    item = db.scalar(
        select(SourceItem).where(
            SourceItem.id == candidate.source_item_id, SourceItem.status == "processed"
        )
    )
    if item is None:
        raise HTTPException(404, "Candidate not found.")
    before = candidate.status
    updated = extraction.reject_candidate(db, candidate_id)
    write_audit_entry(
        db,
        actor="user",
        action="candidate_reject",
        entity_type="candidate",
        entity_id=updated.id,
        source_item_id=updated.source_item_id,
        before={"status": before},
        after={"status": updated.status},
    )
    db.commit()
    return candidate_result(db, updated)


class ConflictResolution(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resolution_note: str = Field(min_length=1, max_length=2000)


@router.get("/conflicts")
def list_conflicts(
    db: Database,
    status: Literal["open", "resolved_by_user", "dismissed"] | None = "open",
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[dict]:
    query = select(Conflict).order_by(Conflict.id.desc()).limit(limit)
    if status is not None:
        query = query.where(Conflict.status == status)
    conflicts = list(db.scalars(query))
    results = []
    for conflict in conflicts:
        visible = db.scalar(
            select(func.count(Candidate.id))
            .join(SourceItem, Candidate.source_item_id == SourceItem.id)
            .where(
                Candidate.id.in_(conflict.candidate_ids),
                SourceItem.status == "processed",
            )
        )
        if visible == len(conflict.candidate_ids):
            results.append(conflict_result(db, conflict))
    return results


@router.post("/conflicts/{conflict_id}/resolve")
def resolve_conflict(conflict_id: RowId, body: ConflictResolution, db: Database) -> dict:
    conflict = db.get(Conflict, conflict_id)
    if conflict is None:
        raise HTTPException(404, "Conflict not found.")
    visible = db.scalar(
        select(func.count(Candidate.id))
        .join(SourceItem, Candidate.source_item_id == SourceItem.id)
        .where(Candidate.id.in_(conflict.candidate_ids), SourceItem.status == "processed")
    )
    if visible != len(conflict.candidate_ids):
        raise HTTPException(404, "Conflict not found.")
    if conflict.status != "open":
        raise HTTPException(409, "Only open conflicts can be resolved.")
    before = conflict.status
    conflict.status = "resolved_by_user"
    conflict.resolution_note = body.resolution_note.strip()
    if not conflict.resolution_note:
        raise HTTPException(422, "Enter a resolution note.")
    write_audit_entry(
        db,
        actor="user",
        action="conflict_resolve",
        entity_type="conflict",
        entity_id=conflict.id,
        before={"status": before},
        after={"status": conflict.status, "resolution_note": conflict.resolution_note},
    )
    db.commit()
    return conflict_result(db, conflict)
