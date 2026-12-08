from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.models import Candidate, Conflict, Document, DocumentChunk, ExtractionRun, SourceItem
from app.services.extraction_conflicts import detect_conflicts


def persist_candidate_drafts(
    db: Session, source_item_id: int, drafts: Sequence[Mapping[str, object]]
) -> list[Candidate]:
    """Persist validated candidate drafts; the caller owns the transaction."""
    item = db.get(SourceItem, source_item_id)
    document = db.scalar(select(Document).where(Document.source_item_id == source_item_id))
    if item is None or document is None or item.status != "processed":
        raise ValueError("Candidates require a processed source document.")
    chunks = list(
        db.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document.id)
            .order_by(DocumentChunk.ordinal)
        )
    )
    for draft in drafts:
        if (
            set(draft) != {"type", "payload", "evidence_text", "locator", "confidence"}
            or draft["type"] not in {"task", "deadline", "event"}
            or not isinstance(draft["payload"], dict)
            or not isinstance(draft["locator"], dict)
            or not isinstance(draft["evidence_text"], str)
            or not draft["evidence_text"].strip()
            or not isinstance(draft["confidence"], (float, int))
            or isinstance(draft["confidence"], bool)
            or not 0 <= draft["confidence"] <= 1
            or draft["evidence_text"] not in document.extracted_text
            or not any(draft["evidence_text"] in chunk.text for chunk in chunks)
            or draft["locator"]
            not in [chunk.locator for chunk in chunks if draft["evidence_text"] in chunk.text]
        ):
            raise ValueError("Candidate draft is invalid or its evidence is not in the source.")

    previous = list(
        db.scalars(
            select(Candidate).where(
                Candidate.source_item_id == source_item_id, Candidate.status == "pending"
            )
        )
    )
    for candidate in previous:
        candidate.status = "superseded"
    external_ai = any(
        isinstance(draft["payload"].get("extracted_by"), str)
        and draft["payload"]["extracted_by"] == "external_ai"
        for draft in drafts
    )
    run = ExtractionRun(
        source_item_id=source_item_id,
        pipeline_version="m6-rules-v1",
        ai_provider="gemini" if external_ai else None,
        model="gemini-2.5-flash" if external_ai else None,
        finished_at=datetime.now(UTC),
    )
    db.add(run)
    db.flush()
    candidates = [
        Candidate(
            extraction_run_id=run.id,
            source_item_id=source_item_id,
            type=draft["type"],
            payload=draft["payload"],
            evidence_text=draft["evidence_text"],
            locator=draft["locator"],
            confidence=draft["confidence"],
        )
        for draft in drafts
    ]
    db.add_all(candidates)
    db.flush()
    existing = list(
        db.scalars(
            select(Candidate)
            .where(
                Candidate.id.not_in([candidate.id for candidate in candidates]),
                Candidate.source_item_id != source_item_id,
                Candidate.status.in_(("pending", "accepted")),
            )
            .join(SourceItem, Candidate.source_item_id == SourceItem.id)
            .where(SourceItem.status == "processed")
        )
    )
    all_mappings = [
        {"id": row.id, "type": row.type, "payload": row.payload} for row in [*existing, *candidates]
    ]
    prior_conflicts = list(db.scalars(select(Conflict).where(Conflict.status == "open")))
    for candidate in candidates:
        for found in detect_conflicts(
            {"id": candidate.id, "type": candidate.type, "payload": candidate.payload},
            [row for row in all_mappings if row["id"] != candidate.id],
        ):
            pair = sorted((found["candidate_id"], found["conflicting_candidate_id"]))
            if any(
                conflict.type == found["type"] and sorted(conflict.candidate_ids) == pair
                for conflict in prior_conflicts
            ):
                continue
            conflict = Conflict(
                type=found["type"],
                candidate_ids=pair,
                description=found["description"],
            )
            db.add(conflict)
            prior_conflicts.append(conflict)
    return candidates


def get_candidate(db: Session, candidate_id: int) -> Candidate:
    candidate = db.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(404, "Candidate not found.")
    return candidate


def reject_candidate(db: Session, candidate_id: int) -> Candidate:
    candidate = get_candidate(db, candidate_id)
    if candidate.status != "pending":
        raise HTTPException(409, "Only pending candidates can be rejected.")
    candidate.status = "rejected"
    return candidate
