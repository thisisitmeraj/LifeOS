from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    false,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.db.timestamps import TimestampMixin


class Source(TimestampMixin, Base):
    __tablename__ = "source"
    __table_args__ = (
        UniqueConstraint("type", "display_name", name="uq_source_type_name"),
        CheckConstraint(
            "type IN ('manual_upload','pasted','watched_folder','gmail','classroom',"
            "'drive','calendar','whatsapp_export')",
            name="ck_source_type",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    type: Mapped[str] = mapped_column(String(32))
    display_name: Mapped[str]
    allow_external_ai: Mapped[bool] = mapped_column(
        Boolean(create_constraint=True, name="ck_source_allow_external_ai"), server_default=false()
    )


class SourceItem(TimestampMixin, Base):
    __tablename__ = "source_item"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "external_id", "content_hash", name="uq_source_item_identity"
        ),
        CheckConstraint(
            "status IN ('new','processed','failed','ignored','needs_ocr')",
            name="ck_source_item_status",
        ),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_id: Mapped[int] = mapped_column(ForeignKey("source.id"))
    # SQLite allows repeated NULLs in a unique key. Manual items share the empty external ID.
    external_id: Mapped[str] = mapped_column(server_default="")
    content_hash: Mapped[str] = mapped_column(String(64))
    received_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.current_timestamp()
    )
    title: Mapped[str]
    raw_path: Mapped[str]
    mime: Mapped[str]
    status: Mapped[str] = mapped_column(String(16), server_default="new")


class Document(TimestampMixin, Base):
    __tablename__ = "document"
    __table_args__ = (
        UniqueConstraint("source_item_id", name="uq_document_source_item"),
        CheckConstraint("extraction_method IN ('native','ocr')", name="ck_document_extraction"),
        CheckConstraint("page_count >= 0", name="ck_document_page_count"),
        CheckConstraint("summary_method IN ('rule','external_ai')", name="ck_document_summary"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    source_item_id: Mapped[int] = mapped_column(ForeignKey("source_item.id"))
    extracted_text: Mapped[str] = mapped_column(Text)
    extraction_method: Mapped[str] = mapped_column(String(16))
    page_count: Mapped[int | None]
    summary: Mapped[str | None] = mapped_column(Text)
    summary_method: Mapped[str | None] = mapped_column(String(16))


class DocumentChunk(TimestampMixin, Base):
    __tablename__ = "document_chunk"
    __table_args__ = (
        UniqueConstraint("document_id", "ordinal", name="uq_document_chunk_ordinal"),
        CheckConstraint("ordinal >= 0", name="ck_document_chunk_ordinal"),
        CheckConstraint("json_type(locator) = 'object'", name="ck_document_chunk_locator"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("document.id", ondelete="CASCADE"))
    ordinal: Mapped[int]
    text: Mapped[str] = mapped_column(Text)
    locator: Mapped[dict] = mapped_column(JSON)
