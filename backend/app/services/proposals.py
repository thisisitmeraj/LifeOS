from datetime import UTC, date, datetime

from fastapi import HTTPException
from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.db.models import Candidate, Proposal, SourceItem, Task, TaskSourceLink
from app.services.audit import write_audit_entry
from app.services.planning import create_task_record
from app.services.rule_extraction import extract_candidates

TASK_FIELDS = ("title", "description", "due_at", "priority")


def _candidate(db: Session, candidate_id: int) -> tuple[Candidate, SourceItem]:
    row = db.execute(
        select(Candidate, SourceItem)
        .join(SourceItem, SourceItem.id == Candidate.source_item_id)
        .where(Candidate.id == candidate_id, SourceItem.status == "processed")
    ).one_or_none()
    if row is None:
        raise HTTPException(404, "Candidate not found.")
    return row


def _proposal_payload(candidate: Candidate) -> dict:
    payload = {key: candidate.payload[key] for key in TASK_FIELDS if key in candidate.payload}
    if payload.get("due_at") is not None:
        evidence = candidate.payload.get("due_evidence")
        grounded = extract_candidates(
            candidate.source_item_id,
            [(f"Task: {candidate.evidence_text}", candidate.locator)],
        )
        if (
            not isinstance(evidence, str)
            or not evidence
            or evidence not in candidate.evidence_text
            or len(grounded) != 1
            or grounded[0]["payload"]["due_at"] != payload["due_at"]
            or grounded[0]["payload"]["due_evidence"] != evidence
            or "ambiguous_date" in grounded[0]["payload"]["flags"]
        ):
            raise HTTPException(422, "Candidate due date is not supported by its source evidence.")
        payload["due_confirmed"] = True
    return payload


def serialize_proposal(proposal: Proposal) -> dict:
    return {
        "id": proposal.id,
        "candidate_id": proposal.candidate_id,
        "kind": proposal.kind,
        "tier": proposal.tier,
        "summary": proposal.summary,
        "rationale": proposal.rationale,
        "payload": proposal.payload,
        "before_snapshot": proposal.before_snapshot,
        "status": proposal.status,
        "created_by": proposal.created_by,
        "decided_at": proposal.decided_at.replace(tzinfo=UTC).isoformat()
        if proposal.decided_at
        else None,
        "decision_note": proposal.decision_note,
    }


def propose_candidate(db: Session, candidate_id: int) -> Proposal:
    db.execute(text("BEGIN IMMEDIATE"))
    candidate, item = _candidate(db, candidate_id)
    if candidate.status != "pending":
        raise HTTPException(409, "Only pending candidates can be proposed.")
    if candidate.type != "task":
        raise HTTPException(422, "Only task candidates can create task proposals.")
    existing = db.scalar(select(Proposal.id).where(Proposal.candidate_id == candidate.id))
    if existing is not None:
        raise HTTPException(409, "A proposal already exists for this candidate.")
    payload = _proposal_payload(candidate)
    if not isinstance(payload.get("title"), str) or not payload["title"].strip():
        raise HTTPException(422, "Candidate is missing a task title.")
    proposal = Proposal(
        candidate_id=candidate.id,
        kind="create_task",
        tier=1,
        summary=f"Create task: {payload['title']}",
        rationale=f"Based on source: {item.title}",
        payload=payload,
        before_snapshot=None,
        status="pending",
        created_by="user",
    )
    db.add(proposal)
    db.flush()
    write_audit_entry(
        db,
        actor="user",
        action="proposal_create",
        entity_type="proposal",
        entity_id=proposal.id,
        proposal_id=proposal.id,
        source_item_id=item.id,
        before=None,
        after={
            "status": proposal.status,
            "kind": proposal.kind,
            "candidate_id": candidate.id,
        },
    )
    db.commit()
    return proposal


def get_proposal(db: Session, proposal_id: int) -> Proposal:
    proposal = db.get(Proposal, proposal_id)
    if proposal is None:
        raise HTTPException(404, "Proposal not found.")
    if proposal.candidate_id is not None:
        _candidate(db, proposal.candidate_id)
    return proposal


def list_proposals(db: Session, status: str | None, limit: int) -> list[Proposal]:
    query = (
        select(Proposal)
        .outerjoin(Candidate, Proposal.candidate_id == Candidate.id)
        .outerjoin(SourceItem, Candidate.source_item_id == SourceItem.id)
        .where(or_(Proposal.candidate_id.is_(None), SourceItem.status == "processed"))
        .order_by(Proposal.id.desc())
        .limit(limit)
    )
    if status is not None:
        query = query.where(Proposal.status == status)
    return list(db.scalars(query))


def decide_proposal(
    db: Session, proposal_id: int, *, approve: bool, decision_note: str | None = None
) -> tuple[Proposal, Task | None]:
    db.execute(text("BEGIN IMMEDIATE"))
    proposal = get_proposal(db, proposal_id)
    if proposal.status != "pending":
        raise HTTPException(409, "Only pending proposals can be decided.")
    if not approve:
        before = {"status": proposal.status}
        proposal.status = "rejected"
        proposal.decided_at = datetime.now(UTC)
        proposal.decision_note = decision_note
        candidate = db.get(Candidate, proposal.candidate_id) if proposal.candidate_id else None
        if candidate is not None and candidate.status == "pending":
            candidate.status = "rejected"
        write_audit_entry(
            db,
            actor="user",
            action="proposal_reject",
            entity_type="proposal",
            entity_id=proposal.id,
            proposal_id=proposal.id,
            source_item_id=candidate.source_item_id if candidate else None,
            before=before,
            after={"status": proposal.status, "decision_note": decision_note},
        )
        db.commit()
        return proposal, None

    if proposal.kind != "create_task" or proposal.candidate_id is None:
        raise HTTPException(409, "This proposal kind is not supported for approval.")
    candidate, item = _candidate(db, proposal.candidate_id)
    if candidate.status != "pending":
        raise HTTPException(409, "The candidate is no longer pending.")
    try:
        task = create_task_record(db, proposal.payload, created_via="approved_candidate")
        db.add(
            TaskSourceLink(
                task_id=task.id,
                source_item_id=item.id,
                candidate_id=candidate.id,
                locator=candidate.locator,
                evidence_text=candidate.evidence_text,
            )
        )
        db.flush()
        task_after = {}
        for column in Task.__table__.columns:
            value = getattr(task, column.name)
            if isinstance(value, (date, datetime)):
                value = value.isoformat()
            task_after[column.name] = value
        before = {"status": proposal.status}
        proposal.status = "applied"
        proposal.decided_at = datetime.now(UTC)
        proposal.decision_note = decision_note
        candidate.status = "accepted"
        write_audit_entry(
            db,
            actor="user",
            action="task_create",
            entity_type="task",
            entity_id=task.id,
            proposal_id=proposal.id,
            source_item_id=item.id,
            before=None,
            after=task_after,
        )
        write_audit_entry(
            db,
            actor="user",
            action="proposal_approve",
            entity_type="proposal",
            entity_id=proposal.id,
            proposal_id=proposal.id,
            source_item_id=item.id,
            before=before,
            after={"status": proposal.status, "task_id": task.id},
        )
        db.commit()
        return proposal, task
    except Exception:
        db.rollback()
        raise
