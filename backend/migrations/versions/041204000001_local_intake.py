"""local intake

Revision ID: 041204000001
Revises: 031201000001
Create Date: 2026-12-04 10:22:37.786638
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "041204000001"
down_revision: str | Sequence[str] | None = "031201000001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "source",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("type", sa.String(length=32), nullable=False),
        sa.Column("display_name", sa.String(), nullable=False),
        sa.Column(
            "allow_external_ai",
            sa.Boolean(create_constraint=True, name="ck_source_allow_external_ai"),
            server_default=sa.text("0"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "type IN ('manual_upload','pasted','watched_folder','gmail','classroom',"
            "'drive','calendar','whatsapp_export')",
            name="ck_source_type",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("type", "display_name", name="uq_source_type_name"),
    )
    op.create_table(
        "source_item",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("external_id", sa.String(), server_default="", nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "received_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column("title", sa.String(), nullable=False),
        sa.Column("raw_path", sa.String(), nullable=False),
        sa.Column("mime", sa.String(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="new", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint(
            "status IN ('new','processed','failed','ignored','needs_ocr')",
            name="ck_source_item_status",
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["source.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_id", "external_id", "content_hash", name="uq_source_item_identity"
        ),
    )
    op.create_table(
        "document",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_item_id", sa.Integer(), nullable=False),
        sa.Column("extracted_text", sa.Text(), nullable=False),
        sa.Column("extraction_method", sa.String(length=16), nullable=False),
        sa.Column("page_count", sa.Integer(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        sa.Column("summary_method", sa.String(length=16), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint("extraction_method IN ('native','ocr')", name="ck_document_extraction"),
        sa.CheckConstraint("summary_method IN ('rule','external_ai')", name="ck_document_summary"),
        sa.CheckConstraint("page_count >= 0", name="ck_document_page_count"),
        sa.ForeignKeyConstraint(
            ["source_item_id"],
            ["source_item.id"],
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_item_id", name="uq_document_source_item"),
    )
    op.create_table(
        "document_chunk",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("document_id", sa.Integer(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("text", sa.Text(), nullable=False),
        sa.Column("locator", sa.JSON(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.CheckConstraint("json_type(locator) = 'object'", name="ck_document_chunk_locator"),
        sa.CheckConstraint("ordinal >= 0", name="ck_document_chunk_ordinal"),
        sa.ForeignKeyConstraint(["document_id"], ["document.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("document_id", "ordinal", name="uq_document_chunk_ordinal"),
    )
    op.execute(
        "CREATE VIRTUAL TABLE document_chunk_fts USING fts5("
        "text, content='document_chunk', content_rowid='id')"
    )
    op.execute("""
        CREATE TRIGGER document_chunk_insert AFTER INSERT ON document_chunk BEGIN
            INSERT INTO document_chunk_fts(rowid, text) VALUES (new.id, new.text);
        END
    """)
    op.execute("""
        CREATE TRIGGER document_chunk_delete AFTER DELETE ON document_chunk BEGIN
            INSERT INTO document_chunk_fts(document_chunk_fts, rowid, text)
            VALUES ('delete', old.id, old.text);
        END
    """)
    op.execute("""
        CREATE TRIGGER document_chunk_update AFTER UPDATE OF id, text ON document_chunk BEGIN
            INSERT INTO document_chunk_fts(document_chunk_fts, rowid, text)
            VALUES ('delete', old.id, old.text);
            INSERT INTO document_chunk_fts(rowid, text) VALUES (new.id, new.text);
        END
    """)


def downgrade() -> None:
    # Dropping the content table also removes its three triggers.
    op.drop_table("document_chunk")
    op.execute("DROP TABLE document_chunk_fts")
    op.drop_table("document")
    op.drop_table("source_item")
    op.drop_table("source")
