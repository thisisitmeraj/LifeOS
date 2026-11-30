import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import Setting


@pytest.fixture
def db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        yield session

    engine.dispose()


def test_setting_saves_and_retrieves_value(db: Session) -> None:
    setting = Setting(
        key="theme",
        value="dark",
    )

    db.add(setting)
    db.commit()

    saved = db.scalar(select(Setting).where(Setting.key == "theme"))

    assert saved is not None
    assert saved.value == "dark"
    assert saved.created_at is not None
    assert saved.updated_at is not None


def test_setting_rejects_duplicate_keys(db: Session) -> None:
    db.add(Setting(key="theme", value="dark"))
    db.commit()

    db.add(Setting(key="theme", value="light"))

    with pytest.raises(IntegrityError):
        db.commit()

    db.rollback()
