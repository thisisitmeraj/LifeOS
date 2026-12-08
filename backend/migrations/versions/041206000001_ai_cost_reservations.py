"""Atomic AI cost reservations."""

import sqlalchemy as sa
from alembic import op

revision = "041206000001"
down_revision = "041205000001"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column(
        "ai_call_log",
        sa.Column("reserved_cost_microusd", sa.Integer(), nullable=False, server_default="0"),
    )


def downgrade():
    op.drop_column("ai_call_log", "reserved_cost_microusd")
