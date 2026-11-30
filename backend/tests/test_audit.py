import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import AuditLog
from app.services.audit import write_audit_entry


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        yield session

    engine.dispose()


def test_write_audit_entry_saves_data(db: Session) -> None:
    entry = write_audit_entry(
        db,
        actor="user",
        action="create",
        entity_type="task",
        entity_id=1,
        after={"title": "Test task"},
        details={"source": "test"},
    )

    assert entry.id is not None
    assert entry.actor == "user"
    assert entry.action == "create"
    assert entry.entity_type == "task"
    assert entry.entity_id == 1

    db.commit()

    saved = db.scalar(select(AuditLog).where(AuditLog.id == entry.id))

    assert saved is not None
    assert saved.after == {"title": "Test task"}
    assert saved.details == {"source": "test"}
    assert saved.timestamp is not None
    assert saved.created_at is not None
    assert saved.updated_at is not None


def test_audit_entry_can_be_rolled_back(db: Session) -> None:
    write_audit_entry(
        db,
        actor="user",
        action="delete",
        entity_type="task",
    )

    db.rollback()

    entries = db.scalars(select(AuditLog)).all()
    assert entries == []


def test_invalid_actor_is_rejected(db: Session) -> None:
    with pytest.raises(IntegrityError):
        write_audit_entry(
            db,
            actor="invalid",
            action="create",
            entity_type="task",
        )

    db.rollback()
