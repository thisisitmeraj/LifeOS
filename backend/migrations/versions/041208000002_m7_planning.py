"""M7 planning and proposals."""

import sqlalchemy as sa
from alembic import op

revision = "041208000002"
down_revision = "041208000001"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "goal",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("area_id", sa.Integer(), sa.ForeignKey("area.id")),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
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
        sa.CheckConstraint("status IN ('active','completed','archived')", name="ck_goal_status"),
    )
    op.create_index("ix_goal_status", "goal", ["status"])
    op.create_table(
        "project",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("area_id", sa.Integer(), sa.ForeignKey("area.id")),
        sa.Column("goal_id", sa.Integer(), sa.ForeignKey("goal.id")),
        sa.Column("target_date", sa.Date(), nullable=True),
        sa.Column("status", sa.String(16), server_default="active", nullable=False),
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
        sa.CheckConstraint("status IN ('active','completed','archived')", name="ck_project_status"),
    )
    op.create_index("ix_project_status", "project", ["status"])
    op.create_table(
        "task",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text()),
        sa.Column("area_id", sa.Integer(), sa.ForeignKey("area.id")),
        sa.Column("project_id", sa.Integer(), sa.ForeignKey("project.id")),
        sa.Column("goal_id", sa.Integer(), sa.ForeignKey("goal.id")),
        sa.Column("status", sa.String(16), server_default="todo", nullable=False),
        sa.Column("priority", sa.Integer(), server_default="2", nullable=False),
        sa.Column("due_at", sa.DateTime(timezone=True)),
        sa.Column("due_confirmed", sa.Boolean(), server_default=sa.text("0"), nullable=False),
        sa.Column("estimate_minutes", sa.Integer()),
        sa.Column("estimate_source", sa.String(24)),
        sa.Column("created_via", sa.String(24), nullable=False),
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
            "status IN ('todo','in_progress','blocked','done','cancelled')",
            name="ck_task_status",
        ),
        sa.CheckConstraint("priority BETWEEN 1 AND 4", name="ck_task_priority"),
        sa.CheckConstraint(
            "estimate_source IS NULL OR estimate_source IN "
            "('user','ai_suggested','default_assumption')",
            name="ck_task_estimate_source",
        ),
        sa.CheckConstraint(
            "(estimate_minutes IS NULL) = (estimate_source IS NULL)",
            name="ck_task_estimate_pair",
        ),
        sa.CheckConstraint("due_confirmed = 0 OR due_at IS NOT NULL", name="ck_task_due_confirmed"),
        sa.CheckConstraint(
            "created_via IN ('manual','approved_candidate','approved_proposal')",
            name="ck_task_created_via",
        ),
    )
    op.create_index("ix_task_status", "task", ["status"])
    op.create_index("ix_task_due_at", "task", ["due_at"])
    op.create_table(
        "task_source_link",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("task.id"), nullable=False),
        sa.Column("source_item_id", sa.Integer(), sa.ForeignKey("source_item.id"), nullable=False),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidate.id")),
        sa.Column("locator", sa.JSON(), nullable=False),
        sa.Column("evidence_text", sa.Text(), nullable=False),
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
        sa.CheckConstraint("json_type(locator) = 'object'", name="ck_task_source_locator"),
        sa.UniqueConstraint("candidate_id", name="uq_task_source_candidate"),
    )
    op.create_table(
        "proposal",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("candidate_id", sa.Integer(), sa.ForeignKey("candidate.id")),
        sa.Column("kind", sa.String(24), nullable=False),
        sa.Column("status", sa.String(16), server_default="pending", nullable=False),
        sa.Column("tier", sa.Integer(), nullable=False),
        sa.Column("summary", sa.String(500), nullable=False),
        sa.Column("rationale", sa.Text()),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("before_snapshot", sa.JSON()),
        sa.Column("created_by", sa.String(16), nullable=False),
        sa.Column("decided_at", sa.DateTime(timezone=True)),
        sa.Column("decision_note", sa.Text()),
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
            "kind IN ('create_task','update_task','delete_record','new_schedule','replan',"
            "'create_goal','calendar_write','send_message','other')",
            name="ck_proposal_kind",
        ),
        sa.CheckConstraint("tier IN (1,2)", name="ck_proposal_tier"),
        sa.CheckConstraint(
            "status IN ('pending','approved','rejected','expired','applied','failed')",
            name="ck_proposal_status",
        ),
        sa.CheckConstraint(
            "created_by IN ('system','assistant','user')", name="ck_proposal_created_by"
        ),
        sa.UniqueConstraint("candidate_id", name="uq_proposal_candidate"),
    )
    op.create_index("ix_proposal_status", "proposal", ["status"])
    with op.batch_alter_table("audit_log") as batch:
        batch.create_foreign_key(
            "fk_audit_log_proposal_id_proposal", "proposal", ["proposal_id"], ["id"]
        )


def downgrade():
    with op.batch_alter_table("audit_log") as batch:
        batch.drop_constraint("fk_audit_log_proposal_id_proposal", type_="foreignkey")
    op.drop_index("ix_proposal_status", table_name="proposal")
    op.drop_table("proposal")
    op.drop_table("task_source_link")
    op.drop_index("ix_task_due_at", table_name="task")
    op.drop_index("ix_task_status", table_name="task")
    op.drop_table("task")
    op.drop_index("ix_project_status", table_name="project")
    op.drop_table("project")
    op.drop_index("ix_goal_status", table_name="goal")
    op.drop_table("goal")
