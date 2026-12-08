import json
from collections.abc import Iterator
from datetime import datetime, timedelta
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import Engine, inspect, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from mellow.db import create_db_engine, create_session_factory
from mellow.log import REDACTED
from mellow.models import (
    MAX_AUDIT_DETAILS_BYTES,
    Approval,
    AuditEvent,
    Job,
    Plan,
    audit_details_json,
)
from tests.support import alembic_config, migrate

NOW = datetime(2026, 12, 8, 12, 0, 0)
HASH = "a" * 64


@pytest.fixture
def engine(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[Engine]:
    path = tmp_path / "models.db"
    monkeypatch.setenv("MELLOW_DATABASE_PATH", str(path))
    migrate(path)
    engine = create_db_engine(path)
    yield engine
    engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    with create_session_factory(engine)() as session:
        yield session


def make_plan(**overrides: object) -> Plan:
    values: dict[str, object] = {
        "status": "awaiting_approval",
        "summary": "Update one album tag.",
        "actions_json": "[]",
        "plan_hash": HASH,
        "created_at": NOW,
        "expires_at": NOW + timedelta(minutes=30),
    }
    values.update(overrides)
    return Plan(**values)


def make_approval(plan: Plan, **overrides: object) -> Approval:
    values: dict[str, object] = {
        "plan_id": plan.id,
        "plan_hash": plan.plan_hash,
        "decision": "approved",
        "decided_by": "user",
        "decided_at": NOW,
        "expires_at": NOW + timedelta(minutes=10),
    }
    values.update(overrides)
    return Approval(**values)


def make_job(plan: Plan, **overrides: object) -> Job:
    values: dict[str, object] = {"plan_id": plan.id, "status": "queued", "created_at": NOW}
    values.update(overrides)
    return Job(**values)


def make_event(**overrides: object) -> AuditEvent:
    values: dict[str, object] = {
        "occurred_at": NOW,
        "actor": "system",
        "action": "plan.created",
        "outcome": "success",
    }
    values.update(overrides)
    return AuditEvent(**values)


def add_plan(session: Session, **overrides: object) -> Plan:
    plan = make_plan(**overrides)
    session.add(plan)
    session.commit()
    return plan


def assert_rejected(session: Session, row: object) -> None:
    session.add(row)
    with pytest.raises(IntegrityError):
        session.commit()
    session.rollback()


# 1. Persistence


def test_all_models_persist_and_reload(session: Session) -> None:
    plan = add_plan(session)
    approval = make_approval(plan)
    job = make_job(plan)
    session.add_all([approval, job])
    session.commit()
    event = make_event(plan_id=plan.id, approval_id=approval.id, job_id=job.id, plan_hash=HASH)
    session.add(event)
    session.commit()
    session.expunge_all()

    stored_plan = session.get(Plan, plan.id)
    assert stored_plan is not None
    assert stored_plan.status == "awaiting_approval"
    assert stored_plan.expires_at == NOW + timedelta(minutes=30)
    assert len(stored_plan.id) == 36
    stored_approval = session.get(Approval, approval.id)
    assert stored_approval is not None
    assert stored_approval.plan_id == plan.id
    stored_job = session.get(Job, job.id)
    assert stored_job is not None
    assert stored_job.status == "queued"
    stored_event = session.scalars(select(AuditEvent)).one()
    assert isinstance(stored_event.id, int)
    assert stored_event.job_id == job.id


def test_plan_can_reference_superseded_plan(session: Session) -> None:
    old = add_plan(session)

    new = add_plan(session, supersedes_plan_id=old.id)

    assert new.supersedes_plan_id == old.id


def test_plan_supersedes_must_reference_existing_plan(session: Session) -> None:
    assert_rejected(session, make_plan(supersedes_plan_id="00000000-0000-4000-8000-000000000000"))


# 2. Plan constraints


@pytest.mark.parametrize(
    "status", ["awaiting_approval", "ready", "approved", "rejected", "expired", "superseded"]
)
def test_plan_accepts_allowed_statuses(session: Session, status: str) -> None:
    assert add_plan(session, status=status).status == status


@pytest.mark.parametrize("status", ["queued", "running", "pending", ""])
def test_plan_rejects_unknown_status(session: Session, status: str) -> None:
    assert_rejected(session, make_plan(status=status))


@pytest.mark.parametrize("plan_hash", ["a" * 63, "a" * 65, ""])
def test_plan_hash_must_be_64_characters(session: Session, plan_hash: str) -> None:
    assert_rejected(session, make_plan(plan_hash=plan_hash))


# 3-4. Approval constraints


def test_rejected_approval_may_omit_expiry(session: Session) -> None:
    plan = add_plan(session)
    session.add(make_approval(plan, decision="rejected", expires_at=None))
    session.commit()


def test_approved_approval_requires_expiry(session: Session) -> None:
    plan = add_plan(session)
    assert_rejected(session, make_approval(plan, expires_at=None))


@pytest.mark.parametrize("decision", ["pending", "APPROVED", ""])
def test_approval_rejects_unknown_decision(session: Session, decision: str) -> None:
    plan = add_plan(session)
    assert_rejected(session, make_approval(plan, decision=decision))


def test_only_one_approval_per_plan(session: Session) -> None:
    plan = add_plan(session)
    session.add(make_approval(plan))
    session.commit()

    assert_rejected(session, make_approval(plan, decision="rejected", expires_at=None))


def test_approval_requires_existing_plan(session: Session) -> None:
    assert_rejected(session, make_approval(make_plan()))


# 5-6. Job constraints


def test_only_one_job_per_plan(session: Session) -> None:
    plan = add_plan(session, status="ready")
    session.add(make_job(plan))
    session.commit()

    assert_rejected(session, make_job(plan))


@pytest.mark.parametrize("status", ["queued", "running", "succeeded", "failed", "cancelled"])
def test_job_accepts_allowed_statuses(session: Session, status: str) -> None:
    plan = add_plan(session)
    session.add(make_job(plan, status=status))
    session.commit()


@pytest.mark.parametrize("status", ["awaiting_approval", "expired", "interrupted", ""])
def test_job_rejects_unknown_status(session: Session, status: str) -> None:
    plan = add_plan(session)
    assert_rejected(session, make_job(plan, status=status))


def test_job_requires_existing_plan(session: Session) -> None:
    assert_rejected(session, make_job(make_plan()))


# 7-10. AuditEvent constraints and immutability


@pytest.mark.parametrize("actor", ["admin", "model", ""])
def test_audit_event_rejects_unknown_actor(session: Session, actor: str) -> None:
    assert_rejected(session, make_event(actor=actor))


@pytest.mark.parametrize("outcome", ["ok", "error", ""])
def test_audit_event_rejects_unknown_outcome(session: Session, outcome: str) -> None:
    assert_rejected(session, make_event(outcome=outcome))


@pytest.mark.parametrize("action", ["plan.deleted", "shell.run", ""])
def test_audit_event_rejects_unknown_action(session: Session, action: str) -> None:
    assert_rejected(session, make_event(action=action))


def test_audit_event_update_is_rejected(session: Session) -> None:
    session.add(make_event())
    session.commit()

    with pytest.raises(IntegrityError, match="append-only"):
        session.execute(text("UPDATE audit_event SET outcome = 'failure'"))
    session.rollback()

    assert session.scalars(select(AuditEvent.outcome)).one() == "success"


def test_audit_event_orm_update_is_rejected(session: Session) -> None:
    event = make_event()
    session.add(event)
    session.commit()

    event.outcome = "failure"
    with pytest.raises(IntegrityError, match="append-only"):
        session.commit()
    session.rollback()


def test_audit_event_delete_is_rejected(session: Session) -> None:
    session.add(make_event())
    session.commit()

    with pytest.raises(IntegrityError, match="append-only"):
        session.execute(text("DELETE FROM audit_event"))
    session.rollback()

    assert len(session.scalars(select(AuditEvent)).all()) == 1


def test_audit_event_references_need_no_existing_rows(session: Session) -> None:
    missing = "00000000-0000-4000-8000-000000000000"

    session.add(make_event(plan_id=missing, approval_id=missing, job_id=missing))
    session.commit()

    assert session.scalars(select(AuditEvent.plan_id)).one() == missing


# AuditEvent details


def test_audit_details_redact_sensitive_keys_and_assignments() -> None:
    details = json.loads(
        audit_details_json(
            {
                "tool_id": "media.update_tags",
                "arguments": {"album": "Example", "api_key": "k1"},
                "reason": "token=abc123 rejected",
            }
        )
    )

    assert details["arguments"] == {"album": "Example", "api_key": REDACTED}
    assert "abc123" not in details["reason"]


def test_audit_details_reject_unknown_fields() -> None:
    with pytest.raises(ValueError, match="not allowed"):
        audit_details_json({"tool_id": "x", "password": "p"})


def test_audit_details_truncate_large_arguments() -> None:
    raw = audit_details_json({"tool_id": "x", "arguments": {"blob": "y" * 10_000}})

    assert len(raw.encode()) <= MAX_AUDIT_DETAILS_BYTES
    assert json.loads(raw) == {"tool_id": "x", "arguments": {"truncated": True}}


def test_audit_details_too_large_without_arguments_is_refused() -> None:
    with pytest.raises(ValueError, match="size limit"):
        audit_details_json({"reason": "y" * 10_000})


# 11. Migration


def test_migration_downgrade_and_upgrade(engine: Engine) -> None:
    tables = {"plan", "approval", "job", "audit_event"}
    triggers_sql = "SELECT name FROM sqlite_master WHERE type = 'trigger' ORDER BY name"

    assert tables <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        triggers = connection.execute(text(triggers_sql)).scalars().all()
    assert triggers == ["audit_event_no_delete", "audit_event_no_update"]
    engine.dispose()

    command.downgrade(alembic_config(), "0001")

    assert not tables & set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        assert connection.execute(text(triggers_sql)).scalars().all() == []
    engine.dispose()

    command.upgrade(alembic_config(), "head")

    assert tables <= set(inspect(engine).get_table_names())
    with engine.connect() as connection:
        assert len(connection.execute(text(triggers_sql)).scalars().all()) == 2


def test_migration_creates_expected_indexes_and_unique_constraints(engine: Engine) -> None:
    inspector = inspect(engine)

    assert {i["name"] for i in inspector.get_indexes("job")} >= {"ix_job_status"}
    assert {i["name"] for i in inspector.get_indexes("audit_event")} >= {
        "ix_audit_event_plan_id",
        "ix_audit_event_job_id",
    }
    assert [u["column_names"] for u in inspector.get_unique_constraints("approval")] == [
        ["plan_id"]
    ]
    assert [u["column_names"] for u in inspector.get_unique_constraints("job")] == [["plan_id"]]
    assert inspector.get_foreign_keys("audit_event") == []
