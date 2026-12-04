from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Path, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select, text
from starlette.concurrency import run_in_threadpool

from app.api.system import Database
from app.db.models import DocumentChunk, SourceItem
from app.services import intake

router = APIRouter(prefix="/api/v1")
RowId = Annotated[int, Path(gt=0, le=2**63 - 1)]


@router.get("/intake/capabilities")
def capabilities() -> dict[str, bool]:
    return {"file_upload": False}


PASTE_BODY_LIMIT = 1024 * 1024


class PasteForm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(min_length=1, max_length=200)
    text: str = Field(min_length=1)


async def request_bytes(request: Request, limit: int) -> bytes:
    data = bytearray()
    async for block in request.stream():
        if len(data) + len(block) > limit:
            raise HTTPException(413, "The intake request exceeds the size limit.")
        data.extend(block)
    return bytes(data)


@router.post("/intake/text", status_code=201)
async def paste(request: Request, response: Response, db: Database) -> dict:
    if request.headers.get("content-type", "").split(";", 1)[0].strip() != "application/json":
        raise HTTPException(415, "Use JSON for pasted text.")
    content = await request_bytes(request, PASTE_BODY_LIMIT)
    try:
        form = PasteForm.model_validate_json(content)
        title = form.title.strip()
        if not title or not title.isprintable():
            raise ValueError
        original = form.text.encode("utf-8")
    except (ValidationError, ValueError):
        raise HTTPException(422, "Enter a valid title and text.") from None
    row, created = await run_in_threadpool(
        intake.create_item, db, title, original, "text/plain", "pasted"
    )
    if not created:
        response.status_code = 200
    return row


@router.get("/intake/items")
def items(db: Database, limit: Annotated[int, Query(ge=1, le=200)] = 200) -> list[dict]:
    rows = db.execute(intake.item_query().order_by(SourceItem.id.desc()).limit(limit))
    return [intake.item_result(*row) for row in rows]


@router.get("/intake/items/{item_id}")
def item(item_id: RowId, db: Database) -> dict:
    return intake.item_result(*intake.get_item(db, item_id))


@router.post("/intake/items/{item_id}/{action}")
def change(item_id: RowId, action: Literal["ignore", "reprocess"], db: Database) -> dict:
    return intake.change_item(db, item_id, action)


@router.get("/documents/{document_id}")
def document(document_id: RowId, db: Database) -> dict:
    row = intake.get_document(db, document_id)
    return {
        "id": row.id,
        "source_item_id": row.source_item_id,
        "summary": row.summary,
        "page_count": row.page_count,
        "extraction_method": row.extraction_method,
    }


@router.get("/documents/{document_id}/chunks")
def chunks(document_id: RowId, db: Database) -> list[dict]:
    db.execute(text("BEGIN"))
    intake.get_document(db, document_id)
    rows = db.scalars(
        select(DocumentChunk)
        .where(DocumentChunk.document_id == document_id)
        .order_by(DocumentChunk.ordinal)
    )
    return [intake.chunk_result(row) for row in rows]


@router.get("/search")
def search(
    q: Annotated[str, Query(min_length=1, max_length=200)],
    db: Database,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
) -> list[dict]:
    return intake.search(db, q, limit)
