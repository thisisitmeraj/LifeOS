import pytest
from sqlalchemy import inspect, select

from app.db.models import (
    Candidate,
    Conflict,
    Document,
    DocumentChunk,
    ExtractionRun,
    Source,
    SourceItem,
)
from app.services.extraction import persist_candidate_drafts


def make_source(db):
    source = Source(type="pasted", display_name="Pasted text")
    db.add(source)
    db.flush()
    item = SourceItem(
        source_id=source.id,
        content_hash="a" * 64,
        title="Course outline",
        raw_path="files/" + "a" * 64,
        mime="text/plain",
        status="processed",
    )
    db.add(item)
    db.flush()
    document = Document(
        source_item_id=item.id,
        extracted_text="Submit report by 2026-12-20.",
        extraction_method="native",
        page_count=None,
    )
    db.add(document)
    db.flush()
    db.add(
        DocumentChunk(
            document_id=document.id,
            ordinal=0,
            text="Submit report by 2026-12-20.",
            locator={"kind": "lines", "start": 1, "end": 1},
        )
    )
    db.commit()
    return item


def draft(due="2026-12-20"):
    return {
        "type": "task",
        "payload": {"title": "Submit report", "due_at": due},
        "evidence_text": "Submit report by 2026-12-20.",
        "locator": {"kind": "lines", "start": 1, "end": 1},
        "confidence": 0.9,
    }


def db_for(client):
    from app.db.session import get_db

    return next(client.app.dependency_overrides[get_db]())


@pytest.mark.parametrize("local_api", [True], indirect=True)
def test_m6_migration_schema(local_api):
    db = db_for(local_api)
    names = set(inspect(db.bind).get_table_names())
    assert {"extraction_run", "candidate", "conflict"} <= names
    db.close()


def test_persist_candidates_and_reject_nonliteral_evidence(local_api):
    db = db_for(local_api)
    item = make_source(db)
    rows = persist_candidate_drafts(db, item.id, [draft()])
    assert len(rows) == 1 and rows[0].status == "pending"
    assert rows[0].evidence_text == "Submit report by 2026-12-20."
    assert rows[0].source_item_id == item.id
    run = db.get(ExtractionRun, rows[0].extraction_run_id)
    assert run.ai_provider is None and run.model is None and run.finished_at is not None
    try:
        persist_candidate_drafts(
            db, item.id, [draft().copy() | {"evidence_text": "invented quote"}]
        )
    except ValueError:
        pass
    else:
        raise AssertionError("nonliteral evidence must be rejected")
    db.rollback()
    db.close()


def test_external_ai_run_records_provider_and_model(local_api):
    db = db_for(local_api)
    item = make_source(db)
    ai_draft = draft()
    ai_draft["payload"] = ai_draft["payload"] | {"extracted_by": "external_ai"}
    candidate = persist_candidate_drafts(db, item.id, [ai_draft])[0]
    run = db.get(ExtractionRun, candidate.extraction_run_id)
    assert run.ai_provider == "gemini"
    assert run.model == "gemini-2.5-flash"
    assert run.finished_at is not None
    db.rollback()
    db.close()


def test_routes_and_explicit_conflict_resolution(local_api):
    db = db_for(local_api)
    item = make_source(db)
    rows = persist_candidate_drafts(db, item.id, [draft(), draft("2026-12-25")])
    conflicts = list(db.scalars(select(Conflict)))
    assert conflicts and all(row.status == "open" for row in conflicts)
    candidate_ids = [row.id for row in rows]
    db.commit()
    db.close()
    client = local_api
    pending = client.get("/api/v1/candidates", params={"status": "pending"})
    assert pending.status_code == 200
    assert {row["id"] for row in pending.json()} >= set(candidate_ids)
    candidate = client.get(f"/api/v1/candidates/{candidate_ids[0]}")
    assert candidate.json()["source_title"] == "Course outline"
    assert "raw_path" not in candidate.json()
    listed = client.get("/api/v1/conflicts")
    assert listed.json()[0]["status"] == "open"
    involved = listed.json()[0]["involved_candidates"]
    assert {row["id"] for row in involved} == set(candidate_ids)
    assert all(row["payload"]["title"] == "Submit report" for row in involved)
    assert all(row["evidence_text"] == "Submit report by 2026-12-20." for row in involved)
    assert all(row["locator"] == {"kind": "lines", "start": 1, "end": 1} for row in involved)
    assert all(row["source_title"] == "Course outline" for row in involved)
    assert all("raw_path" not in row and "content" not in row for row in involved)
    conflict_id = listed.json()[0]["id"]
    assert (
        client.post(
            f"/api/v1/conflicts/{conflict_id}/resolve", json={"resolution_note": "Use later date"}
        ).status_code
        == 200
    )
    assert (
        client.get("/api/v1/conflicts", params={"status": "resolved_by_user"}).json()[0]["status"]
        == "resolved_by_user"
    )
    assert (
        client.post(f"/api/v1/candidates/{candidate_ids[0]}/reject").json()["status"] == "rejected"
    )


def test_reprocessing_supersedes_only_pending(local_api):
    db = db_for(local_api)
    item = make_source(db)
    first = persist_candidate_drafts(db, item.id, [draft()])[0]
    first.status = "accepted"
    db.commit()
    second = persist_candidate_drafts(db, item.id, [draft("2026-12-22")])[0]
    assert first.status == "accepted"
    assert second.status == "pending"
    assert len(list(db.scalars(select(Candidate)))) == 2
    assert list(db.scalars(select(Conflict))) == []
    db.close()


def test_ignored_source_hides_candidates_and_conflicts(local_api):
    db = db_for(local_api)
    item = make_source(db)
    rows = persist_candidate_drafts(db, item.id, [draft(), draft("2026-12-25")])
    candidate_id = rows[0].id
    item.status = "ignored"
    db.commit()
    db.close()
    assert local_api.get(f"/api/v1/candidates/{candidate_id}").status_code == 404
    assert local_api.post(f"/api/v1/candidates/{candidate_id}/reject").status_code == 404
    assert local_api.get("/api/v1/candidates").json() == []
    assert local_api.get("/api/v1/conflicts").json() == []
