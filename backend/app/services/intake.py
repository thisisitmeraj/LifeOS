import hashlib
import json
import re
from datetime import UTC
from itertools import islice
from pathlib import Path
from tempfile import NamedTemporaryFile

from fastapi import HTTPException
from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session

from app import config
from app.db.models import Document, DocumentChunk, Setting, Source, SourceItem
from app.services.audit import write_audit_entry
from app.services.file_extraction import DOCX, PDF, XLSX, extract_office, extract_pdf
from app.services.text_extraction import extract_text

SOURCE_NAMES = {"pasted": "Pasted text", "manual_upload": "File uploads"}
MAX_ORIGINAL_BYTES = 8 * 1024 * 1024
MAX_CHUNK_CHARS = 2000
MAX_CHUNKS = 5000


def item_result(item: SourceItem, source: Source, document_id: int | None) -> dict:
    return {
        "id": item.id,
        "title": item.title,
        "source_id": source.id,
        "source_type": source.type,
        "allow_external_ai": source.allow_external_ai,
        "received_at": item.received_at.replace(tzinfo=UTC),
        "mime": item.mime,
        "status": item.status,
        "content_hash": item.content_hash,
        "document_id": document_id,
    }


def chunk_result(chunk: DocumentChunk) -> dict:
    return {
        "id": chunk.id,
        "document_id": chunk.document_id,
        "ordinal": chunk.ordinal,
        "text": chunk.text,
        "locator": chunk.locator,
    }


def item_query():
    return (
        select(SourceItem, Source, Document.id)
        .join(Source, SourceItem.source_id == Source.id)
        .outerjoin(Document, Document.source_item_id == SourceItem.id)
    )


def get_item(db: Session, item_id: int):
    row = db.execute(item_query().where(SourceItem.id == item_id)).one_or_none()
    if row is None:
        raise HTTPException(404, "Source item not found.")
    return row


def get_document(db: Session, document_id: int) -> Document:
    document = db.scalar(
        select(Document)
        .join(SourceItem)
        .where(Document.id == document_id, SourceItem.status == "processed")
    )
    if document is None:
        raise HTTPException(404, "Document not found.")
    return document


def store_original(content: bytes, digest: str) -> None:
    originals = config.DATA_DIR / "files"
    originals.mkdir(parents=True, exist_ok=True)
    destination = originals / digest
    if not destination.exists():
        with NamedTemporaryFile(dir=originals, delete=False) as pending:
            staged = Path(pending.name)
        try:
            staged.write_bytes(content)
            staged.replace(destination)
        finally:
            staged.unlink(missing_ok=True)


def limit_chunks(parts: list[tuple[str, dict]]) -> list[tuple[str, dict]]:
    chunks = []
    for body, locator in parts:
        if len(body) <= MAX_CHUNK_CHARS:
            chunks.append((body, locator))
        else:
            start = 0
            while start < len(body):
                end = min(start + MAX_CHUNK_CHARS, len(body))
                if end < len(body):
                    end = next((i for i in range(end, start, -1) if body[i - 1].isspace()), end)
                chunks.append((body[start:end], locator | {"start_char": start, "end_char": end}))
                start = end
        if len(chunks) > MAX_CHUNKS:
            raise HTTPException(413, "The document contains too many text segments.")
    return chunks


def extract_parts(content: bytes, mime: str) -> tuple[list[tuple[str, dict]], int | None]:
    if mime == PDF:
        return extract_pdf(content)
    if mime in (DOCX, XLSX):
        return extract_office(content, mime, MAX_CHUNKS)
    if mime not in ("text/plain", "text/markdown"):
        raise HTTPException(415, "The source format is unavailable.")
    try:
        if b"\x00" in content:
            raise ValueError
        if len(content) > 100_000:
            # Bound line objects before splitlines and paragraph grouping allocate them.
            breaks = re.finditer(
                r"\r\n|[\n\r\v\f\x1c-\x1e\x85\u2028\u2029]", content.decode("utf-8")
            )
            if next(islice(breaks, 100_000, None), None):
                raise HTTPException(413, "The text exceeds the line limit.")
        parts = [
            (part.text, {"kind": "lines", "start": part.start_line, "end": part.end_line})
            for part in extract_text(content)
        ]
    except ValueError:
        raise HTTPException(422, "Plain text must be valid UTF-8 text.") from None
    if not parts:
        raise HTTPException(422, "Enter text with at least one non-whitespace character.")
    return parts, None


def write_document(
    db: Session,
    item: SourceItem,
    parts: list[tuple[str, dict]],
    pages: int | None,
) -> int | None:
    document = db.scalar(select(Document).where(Document.source_item_id == item.id))
    if not parts:
        item.status = "needs_ocr"
        if document is not None:
            db.delete(document)
        return None
    item.status = "processed"
    if document is None:
        document = Document(source_item_id=item.id, extraction_method="native")
        db.add(document)
    else:
        db.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    document.extracted_text = "\n\n".join(body for body, _ in parts)
    document.page_count = pages
    document.summary = parts[0][0].splitlines()[0][:240]
    document.summary_method = "rule"
    db.flush()
    db.add_all(
        DocumentChunk(document_id=document.id, ordinal=i, text=body, locator=locator)
        for i, (body, locator) in enumerate(limit_chunks(parts))
    )
    db.flush()
    from app.services.extraction import persist_candidate_drafts
    from app.services.rule_extraction import extract_candidates

    chunk_rows = list(
        db.scalars(
            select(DocumentChunk)
            .where(DocumentChunk.document_id == document.id)
            .order_by(DocumentChunk.ordinal)
        )
    )
    chunks = [(chunk.text, chunk.locator) for chunk in chunk_rows]
    drafts = extract_candidates(item.id, chunks)
    persist_candidate_drafts(db, item.id, drafts)
    return document.id


def add_ai_candidates(db: Session, item_id: int) -> None:
    item, source, _ = get_item(db, item_id)
    if item.status != "processed" or not source.allow_external_ai:
        return
    settings = {
        row.key: row.value
        for row in db.scalars(select(Setting))
        if row.key in {"ai_mode", "ai_daily_call_budget", "ai_daily_cost_budget_usd"}
    }
    if settings.get("ai_mode") != "external_optional":
        return
    try:
        call_budget = int(settings.get("ai_daily_call_budget", "0"))
        cost_budget = float(settings.get("ai_daily_cost_budget_usd", "0"))
    except ValueError:
        return
    if call_budget <= 0 or cost_budget <= 0:
        return

    document = db.scalar(select(Document).where(Document.source_item_id == item_id))
    if document is None:
        return
    chunks = list(
        db.execute(
            select(DocumentChunk.text, DocumentChunk.locator)
            .where(DocumentChunk.document_id == document.id)
            .order_by(DocumentChunk.ordinal)
        )
    )
    from app.ai.gemini import GeminiProvider
    from app.services.ai_extraction import extract_ai_candidates
    from app.services.extraction import persist_candidate_drafts
    from app.services.rule_extraction import extract_candidates

    chunk_data = [(text, locator) for text, locator in chunks]
    ai_drafts = extract_ai_candidates(
        db,
        GeminiProvider(),
        source_id=source.id,
        chunks=chunk_data,
        daily_call_budget=call_budget,
        daily_cost_budget_usd=cost_budget,
    )
    if not ai_drafts:
        return

    drafts = extract_candidates(item_id, chunk_data)
    known = {
        (draft["evidence_text"].casefold(), draft["payload"].get("due_at")) for draft in drafts
    }
    added = False
    for draft in ai_drafts:
        key = (draft["evidence_text"].casefold(), draft["payload"].get("due_at"))
        if key not in known:
            drafts.append(draft)
            known.add(key)
            added = True
    if added:
        persist_candidate_drafts(db, item_id, drafts)
        db.commit()


def create_item(db: Session, title: str, content: bytes, mime: str, source_type: str):
    digest = hashlib.sha256(content).hexdigest()
    parts, pages = extract_parts(content, mime)
    db.execute(text("BEGIN IMMEDIATE"))
    source = db.scalar(
        select(Source).where(
            Source.type == source_type, Source.display_name == SOURCE_NAMES[source_type]
        )
    )
    if source is None:
        source = Source(type=source_type, display_name=SOURCE_NAMES[source_type])
        db.add(source)
        db.flush()
    existing = db.execute(
        item_query().where(
            SourceItem.source_id == source.id,
            SourceItem.external_id == "",
            SourceItem.content_hash == digest,
        )
    ).one_or_none()
    if existing is not None:
        return item_result(*existing), False
    item = SourceItem(
        source_id=source.id,
        external_id="",
        content_hash=digest,
        title=title,
        raw_path=f"files/{digest}",
        mime=mime,
        status="new",
    )
    db.add(item)
    db.flush()
    document_id = write_document(db, item, parts, pages)
    audit_state(db, item, "ingest", None)
    try:
        store_original(content, digest)
    except OSError:
        raise HTTPException(503, "Could not store the source locally.") from None
    db.commit()
    add_ai_candidates(db, item.id)
    return item_result(item, source, document_id), True


def audit_state(db: Session, item: SourceItem, action: str, previous: str | None) -> None:
    write_audit_entry(
        db,
        actor="user",
        action=action,
        entity_type="source_item",
        entity_id=item.id,
        source_item_id=item.id,
        before={"status": previous} if previous else None,
        after={"status": item.status},
    )


def change_item(db: Session, item_id: int, action: str) -> dict:
    db.execute(text("BEGIN IMMEDIATE"))
    item, source, document_id = get_item(db, item_id)
    previous = item.status
    if action == "ignore":
        if previous == "ignored":
            return item_result(item, source, document_id)
        item.status = "ignored"
    else:
        if not re.fullmatch(r"[a-f0-9]{64}", item.content_hash):
            raise HTTPException(503, "The stored source reference is invalid.")
        try:
            with (config.DATA_DIR / "files" / item.content_hash).open("rb") as original:
                content = original.read(MAX_ORIGINAL_BYTES + 1)
        except OSError:
            raise HTTPException(503, "The stored source could not be read.") from None
        if (
            len(content) > MAX_ORIGINAL_BYTES
            or hashlib.sha256(content).hexdigest() != item.content_hash
        ):
            raise HTTPException(503, "The stored source failed its integrity check.")
        document_id = write_document(db, item, *extract_parts(content, item.mime))
    audit_state(db, item, action, previous)
    db.commit()
    if action == "reprocess":
        add_ai_candidates(db, item_id)
    return item_result(item, source, document_id)


def search(db: Session, query: str, limit: int) -> list[dict]:
    terms = re.findall(r"[^\W_]+", query)
    if not terms:
        raise HTTPException(422, "Enter at least one search term.")
    matches = db.execute(
        text(
            "SELECT dc.id, dc.document_id, dc.ordinal, dc.text, dc.locator, "
            "d.source_item_id, si.title "
            "FROM document_chunk_fts JOIN document_chunk dc ON dc.id = document_chunk_fts.rowid "
            "JOIN document d ON d.id = dc.document_id "
            "JOIN source_item si ON si.id = d.source_item_id "
            "WHERE document_chunk_fts MATCH :query AND si.status = 'processed' "
            "ORDER BY document_chunk_fts.rank, dc.id LIMIT :limit"
        ),
        {"query": " ".join(f'"{term}"' for term in terms), "limit": limit},
    ).mappings()
    return [dict(row, locator=json.loads(row["locator"])) for row in matches]
