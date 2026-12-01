from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session

from app import config
from app.db.base import Base
from app.db.session import configure_sqlite_connection, get_db
from app.main import app


@pytest.fixture
def local_api(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    database = tmp_path / "fixture.db"
    monkeypatch.setattr(config, "DATABASE_PATH", database)
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setenv("LIFEOS_LOCAL_API_TOKEN", "synthetic-api-test-token")
    engine = create_engine(f"sqlite:///{database.as_posix()}")
    event.listen(engine, "connect", configure_sqlite_connection)
    Base.metadata.create_all(engine)

    def session():
        with Session(engine) as db:
            yield db

    app.dependency_overrides[get_db] = session
    try:
        with TestClient(
            app, base_url="http://localhost", headers={"X-LifeOS-Token": "synthetic-api-test-token"}
        ) as client:
            yield client
    finally:
        del app.dependency_overrides[get_db]
        engine.dispose()
