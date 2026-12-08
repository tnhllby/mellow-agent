"""Core Platform tables: plan, approval, job, audit_event.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# Values are fixed in this revision; later changes need a new migration.
_PLAN_STATUSES = "'awaiting_approval', 'ready', 'approved', 'rejected', 'expired', 'superseded'"
_JOB_STATUSES = "'queued', 'running', 'succeeded', 'failed', 'cancelled'"
_AUDIT_ACTIONS = (
    "'plan.created', 'plan.expired', 'plan.rejected', 'plan.superseded', "
    "'approval.granted', 'approval.denied', "
    "'job.queued', 'job.started', 'job.succeeded', 'job.failed', 'job.cancelled', "
    "'job.interrupted', 'tool.executed'"
)


def upgrade() -> None:
    op.create_table(
        "plan",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("actions_json", sa.Text(), nullable=False),
        sa.Column("plan_hash", sa.String(64), nullable=False),
        sa.Column("supersedes_plan_id", sa.String(36), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_plan"),
        sa.ForeignKeyConstraint(
            ["supersedes_plan_id"], ["plan.id"], name="fk_plan_supersedes_plan_id_plan"
        ),
        sa.CheckConstraint(f"status IN ({_PLAN_STATUSES})", name="ck_plan_status"),
        sa.CheckConstraint("length(plan_hash) = 64", name="ck_plan_plan_hash_length"),
    )
    op.create_table(
        "approval",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("plan_id", sa.String(36), nullable=False),
        sa.Column("plan_hash", sa.String(64), nullable=False),
        sa.Column("decision", sa.Text(), nullable=False),
        sa.Column("decided_by", sa.Text(), nullable=False),
        sa.Column("decided_at", sa.DateTime(), nullable=False),
        sa.Column("expires_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_approval"),
        sa.ForeignKeyConstraint(["plan_id"], ["plan.id"], name="fk_approval_plan_id_plan"),
        sa.UniqueConstraint("plan_id", name="uq_approval_plan_id"),
        sa.CheckConstraint("decision IN ('approved', 'rejected')", name="ck_approval_decision"),
        sa.CheckConstraint(
            "decision = 'rejected' OR expires_at IS NOT NULL",
            name="ck_approval_approved_requires_expiry",
        ),
    )
    op.create_table(
        "job",
        sa.Column("id", sa.String(36), nullable=False),
        sa.Column("plan_id", sa.String(36), nullable=False),
        sa.Column("status", sa.Text(), nullable=False),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("result_summary", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("started_at", sa.DateTime(), nullable=True),
        sa.Column("finished_at", sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_job"),
        sa.ForeignKeyConstraint(["plan_id"], ["plan.id"], name="fk_job_plan_id_plan"),
        sa.UniqueConstraint("plan_id", name="uq_job_plan_id"),
        sa.CheckConstraint(f"status IN ({_JOB_STATUSES})", name="ck_job_status"),
    )
    op.create_index("ix_job_status", "job", ["status"])
    op.create_table(
        "audit_event",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("actor", sa.Text(), nullable=False),
        sa.Column("action", sa.Text(), nullable=False),
        sa.Column("outcome", sa.Text(), nullable=False),
        sa.Column("correlation_id", sa.Text(), nullable=True),
        sa.Column("plan_id", sa.String(36), nullable=True),
        sa.Column("approval_id", sa.String(36), nullable=True),
        sa.Column("job_id", sa.String(36), nullable=True),
        sa.Column("plan_hash", sa.String(64), nullable=True),
        sa.Column("error_code", sa.Text(), nullable=True),
        sa.Column("details_json", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="pk_audit_event"),
        sa.CheckConstraint("actor IN ('user', 'agent', 'system')", name="ck_audit_event_actor"),
        sa.CheckConstraint(
            "outcome IN ('success', 'failure', 'denied')", name="ck_audit_event_outcome"
        ),
        sa.CheckConstraint(f"action IN ({_AUDIT_ACTIONS})", name="ck_audit_event_action"),
    )
    op.create_index("ix_audit_event_plan_id", "audit_event", ["plan_id"])
    op.create_index("ix_audit_event_job_id", "audit_event", ["job_id"])

    # Append-only audit log, enforced by the database.
    op.execute(
        "CREATE TRIGGER audit_event_no_update BEFORE UPDATE ON audit_event "
        "BEGIN SELECT RAISE(ABORT, 'audit_event is append-only'); END"
    )
    op.execute(
        "CREATE TRIGGER audit_event_no_delete BEFORE DELETE ON audit_event "
        "BEGIN SELECT RAISE(ABORT, 'audit_event is append-only'); END"
    )


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS audit_event_no_delete")
    op.execute("DROP TRIGGER IF EXISTS audit_event_no_update")
    op.drop_index("ix_audit_event_job_id", table_name="audit_event")
    op.drop_index("ix_audit_event_plan_id", table_name="audit_event")
    op.drop_table("audit_event")
    op.drop_index("ix_job_status", table_name="job")
    op.drop_table("job")
    op.drop_table("approval")
    op.drop_table("plan")
