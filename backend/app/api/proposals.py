from typing import Annotated, Literal

from fastapi import APIRouter, Path, Query
from pydantic import BaseModel, ConfigDict, Field

from app.api.system import Database
from app.services import proposals
from app.services.proposals import _candidate, serialize_proposal

router = APIRouter(prefix="/api/v1")
RowId = Annotated[int, Path(gt=0, le=2**63 - 1)]


class DecisionForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision_note: str | None = Field(default=None, max_length=2000)


class EmptyForm(BaseModel):
    model_config = ConfigDict(extra="forbid")


def proposal_result(db, proposal, *, include_candidate: bool = False) -> dict:
    result = serialize_proposal(proposal)
    if include_candidate and proposal.candidate_id is not None:
        candidate, item = _candidate(db, proposal.candidate_id)
        result["candidate"] = {
            "id": candidate.id,
            "source_item_id": candidate.source_item_id,
            "evidence_text": candidate.evidence_text,
            "locator": candidate.locator,
            "source_title": item.title,
        }
    return result


@router.post("/candidates/{candidate_id}/propose", status_code=201)
def propose_candidate(candidate_id: RowId, db: Database, body: EmptyForm | None = None) -> dict:
    proposal = proposals.propose_candidate(db, candidate_id)
    return proposal_result(db, proposal, include_candidate=True)


@router.get("/proposals")
def list_proposals(
    db: Database,
    status: Literal["pending", "approved", "rejected", "expired", "applied", "failed"]
    | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> list[dict]:
    return [
        proposal_result(db, row, include_candidate=True)
        for row in proposals.list_proposals(db, status, limit)
    ]


@router.get("/proposals/{proposal_id}")
def get_proposal(proposal_id: RowId, db: Database) -> dict:
    row = proposals.get_proposal(db, proposal_id)
    return proposal_result(db, row, include_candidate=True)


@router.post("/proposals/{proposal_id}/approve")
def approve_proposal(proposal_id: RowId, db: Database, body: DecisionForm | None = None) -> dict:
    proposal, task = proposals.decide_proposal(
        db, proposal_id, approve=True, decision_note=body.decision_note if body else None
    )
    result = proposal_result(db, proposal, include_candidate=True)
    result["task_id"] = task.id if task else None
    return result


@router.post("/proposals/{proposal_id}/reject")
def reject_proposal(proposal_id: RowId, db: Database, body: DecisionForm | None = None) -> dict:
    proposal, _ = proposals.decide_proposal(
        db, proposal_id, approve=False, decision_note=body.decision_note if body else None
    )
    return proposal_result(db, proposal, include_candidate=True)
