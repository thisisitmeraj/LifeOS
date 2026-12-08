"""AI call metadata log

Revision ID: 041205000001
Revises: 041204000001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "041205000001"
down_revision: str | Sequence[str] | None = "041204000001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "ai_call_log",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "timestamp",
            sa.DateTime(timezone=True),
            server_default=sa.func.current_timestamp(),
            nullable=False,
        ),
        sa.Column("provider", sa.String(40), nullable=False),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("source_id", sa.Integer()),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("input_tokens", sa.Integer()),
        sa.Column("output_tokens", sa.Integer()),
        sa.Column("cost_usd", sa.Float()),
        sa.Column("error_code", sa.String(40)),
    )
    op.create_index("ix_ai_call_log_timestamp", "ai_call_log", ["timestamp"])


def downgrade() -> None:
    op.drop_index("ix_ai_call_log_timestamp", table_name="ai_call_log")
    op.drop_table("ai_call_log")
