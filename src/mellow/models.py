"""Core Platform domain models: Plan, Approval, Job and AuditEvent.

Storage conventions:
- IDs are UUID strings (36 characters).
- Timestamps are naive `datetime` values in UTC (SQLite has no time-zone type).
- Lifecycle rules (approval, execution, expiry) live in later Core Platform steps, not here.
"""

import json
from collections.abc import Mapping
from datetime import datetime
from typing import cast
from uuid import uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from mellow.db import Base
from mellow.log import JsonFormatter, redact_keys

PLAN_STATUSES = ("awaiting_approval", "ready", "approved", "rejected", "expired", "superseded")
APPROVAL_DECISIONS = ("approved", "rejected")
JOB_STATUSES = ("queued", "running", "succeeded", "failed", "cancelled")
AUDIT_ACTORS = ("user", "agent", "system")
AUDIT_OUTCOMES = ("success", "failure", "denied")
AUDIT_ACTIONS = (
    "plan.created",
    "plan.expired",
    "plan.rejected",
    "plan.superseded",
    "approval.granted",
    "approval.denied",
    "job.queued",
    "job.started",
    "job.succeeded",
    "job.failed",
    "job.cancelled",
    "job.interrupted",
    "tool.executed",
)

AUDIT_DETAIL_FIELDS = frozenset(
    {"tool_id", "tool_version", "risk", "target", "arguments", "duration_ms", "reason"}
)
MAX_AUDIT_DETAILS_BYTES = 4096


def _in(column: str, values: tuple[str, ...]) -> str:
    return f"{column} IN ({', '.join(repr(value) for value in values)})"


def _new_id() -> str:
    return str(uuid4())


class Plan(Base):
    __tablename__ = "plan"
    __table_args__ = (
        CheckConstraint(_in("status", PLAN_STATUSES), name="status"),
        CheckConstraint("length(plan_hash) = 64", name="plan_hash_length"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    status: Mapped[str] = mapped_column(Text)
    summary: Mapped[str] = mapped_column(Text)
    actions_json: Mapped[str] = mapped_column(Text)
    plan_hash: Mapped[str] = mapped_column(String(64))
    supersedes_plan_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("plan.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)


class Approval(Base):
    """Written once per plan; never updated (application convention)."""

    __tablename__ = "approval"
    __table_args__ = (
        CheckConstraint(_in("decision", APPROVAL_DECISIONS), name="decision"),
        CheckConstraint(
            "decision = 'rejected' OR expires_at IS NOT NULL", name="approved_requires_expiry"
        ),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("plan.id"), unique=True)
    plan_hash: Mapped[str] = mapped_column(String(64))
    decision: Mapped[str] = mapped_column(Text)
    # Authenticated server-side identity only; never taken from model output or request bodies.
    decided_by: Mapped[str] = mapped_column(Text)
    decided_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime)


class Job(Base):
    __tablename__ = "job"
    __table_args__ = (CheckConstraint(_in("status", JOB_STATUSES), name="status"),)

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_new_id)
    plan_id: Mapped[str] = mapped_column(String(36), ForeignKey("plan.id"), unique=True)
    status: Mapped[str] = mapped_column(Text, index=True)
    error_code: Mapped[str | None] = mapped_column(Text)
    result_summary: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime)
    started_at: Mapped[datetime | None] = mapped_column(DateTime)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)


class AuditEvent(Base):
    """Append-only; database triggers reject UPDATE and DELETE (migration 0002).

    plan_id, approval_id and job_id are plain values, not foreign keys, so audit records
    never depend on other rows.
    """

    __tablename__ = "audit_event"
    __table_args__ = (
        CheckConstraint(_in("actor", AUDIT_ACTORS), name="actor"),
        CheckConstraint(_in("outcome", AUDIT_OUTCOMES), name="outcome"),
        CheckConstraint(_in("action", AUDIT_ACTIONS), name="action"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime)
    actor: Mapped[str] = mapped_column(Text)
    action: Mapped[str] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(Text)
    correlation_id: Mapped[str | None] = mapped_column(Text)
    plan_id: Mapped[str | None] = mapped_column(String(36), index=True)
    approval_id: Mapped[str | None] = mapped_column(String(36))
    job_id: Mapped[str | None] = mapped_column(String(36), index=True)
    plan_hash: Mapped[str | None] = mapped_column(String(64))
    error_code: Mapped[str | None] = mapped_column(Text)
    details_json: Mapped[str | None] = mapped_column(Text)


# Pattern-based redaction of free text ("token=…"), shared with the F4 log formatter.
_TEXT_REDACTOR = JsonFormatter()


def _serialize_details(details: Mapping[str, object]) -> str:
    text = json.dumps(details, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return _TEXT_REDACTOR.redact(text)


def audit_details_json(details: Mapping[str, object]) -> str:
    """Serialize AuditEvent details: allowlisted keys, F4 redaction, at most 4 KB.

    If the result is too large, `arguments` is replaced with {"truncated": true}. If it is
    still too large, a ValueError is raised rather than storing oversized details.
    """
    unknown = set(details) - AUDIT_DETAIL_FIELDS
    if unknown:
        raise ValueError(f"audit details fields not allowed: {sorted(unknown)}")
    redacted = cast(dict[str, object], redact_keys(details))
    text = _serialize_details(redacted)
    if len(text.encode()) > MAX_AUDIT_DETAILS_BYTES and "arguments" in redacted:
        redacted["arguments"] = {"truncated": True}
        text = _serialize_details(redacted)
    if len(text.encode()) > MAX_AUDIT_DETAILS_BYTES:
        raise ValueError("audit details exceed the size limit")
    return text
