"""M6 extraction candidates and conflicts."""

import sqlalchemy as sa
from alembic import op

revision = "041208000001"
down_revision = "041206000001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "extraction_run",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("source_item_id", sa.Integer(), sa.ForeignKey("source_item.id"), nullable=False),
        sa.Column("pipeline_version", sa.String(40), nullable=False),
        sa.Column("ai_provider", sa.String(40)),
        sa.Column("model", sa.String(100)),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("finished_at", sa.DateTime(timezone=True)),
        sa.Column("status", sa.String(16), server_default="completed", nullable=False),
        sa.Column("error", sa.Text()),
        sa.CheckConstraint("status IN ('completed','failed')", name="ck_extraction_run_status"),
    )
    op.create_table(
        "candidate",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "extraction_run_id", sa.Integer(), sa.ForeignKey("extraction_run.id"), nullable=False
        ),
        sa.Column("source_item_id", sa.Integer(), sa.ForeignKey("source_item.id"), nullable=False),
        sa.Column("type", sa.String(16), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=False),
        sa.Column("locator", sa.JSON(), nullable=False),
        sa.Column("confidence", sa.Double(), nullable=False),
        sa.Column("status", sa.String(16), server_default="pending", nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.CheckConstraint("type IN ('task','deadline','event')", name="ck_candidate_type"),
        sa.CheckConstraint(
            "status IN ('pending','accepted','rejected','merged','superseded')",
            name="ck_candidate_status",
        ),
        sa.CheckConstraint("confidence >= 0 AND confidence <= 1", name="ck_candidate_confidence"),
        sa.CheckConstraint("json_type(payload) = 'object'", name="ck_candidate_payload"),
        sa.CheckConstraint("json_type(locator) = 'object'", name="ck_candidate_locator"),
    )
    op.create_index("ix_candidate_status", "candidate", ["status"])
    op.create_index("ix_candidate_source_item_id", "candidate", ["source_item_id"])
    op.create_table(
        "conflict",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("type", sa.String(32), nullable=False),
        sa.Column("candidate_ids", sa.JSON(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), server_default="open", nullable=False),
        sa.Column("resolution_note", sa.Text()),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "type IN ('deadline_mismatch','duplicate_suspect','availability_clash','missing_info')",
            name="ck_conflict_type",
        ),
        sa.CheckConstraint(
            "status IN ('open','resolved_by_user','dismissed')", name="ck_conflict_status"
        ),
        sa.CheckConstraint("json_type(candidate_ids) = 'array'", name="ck_conflict_candidate_ids"),
    )
    op.create_index("ix_conflict_status", "conflict", ["status"])


def downgrade():
    op.drop_index("ix_conflict_status", table_name="conflict")
    op.drop_table("conflict")
    op.drop_index("ix_candidate_source_item_id", table_name="candidate")
    op.drop_index("ix_candidate_status", table_name="candidate")
    op.drop_table("candidate")
    op.drop_table("extraction_run")
