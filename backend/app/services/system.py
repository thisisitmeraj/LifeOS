import os
import platform
import shutil
import sqlite3
import tempfile
from contextlib import closing
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.db.models import Setting
from app.secrets import credential_storage_available


def system_status(db: Session, data_dir: Path) -> dict:
    try:
        db.execute(select(Setting.id).limit(1))
        database_ok = True
    except SQLAlchemyError:
        database_ok = False
    return {
        "database_ok": database_ok,
        "ai_mode": "rules_only",
        "credential_storage_available": credential_storage_available(),
        "disk_free_bytes": shutil.disk_usage(data_dir).free,
        "versions": {
            "python": platform.python_version(),
            "fastapi": version("fastapi"),
            "sqlite": sqlite3.sqlite_version,
        },
    }


def backup_database(database_path: Path, data_dir: Path) -> str:
    if not database_path.is_file():
        raise FileNotFoundError("No database exists yet.")
    directory = data_dir / "backups"
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    fd, filename = tempfile.mkstemp(prefix=f"lifeos_{stamp}_", suffix=".partial", dir=directory)
    os.close(fd)
    partial = Path(filename)
    snapshot = partial.with_suffix(".db")
    try:
        with closing(sqlite3.connect(database_path.as_uri() + "?mode=ro", uri=True)) as source:
            with closing(sqlite3.connect(filename)) as destination:
                source.backup(destination)
                if destination.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise RuntimeError("Backup integrity check failed.")
        partial.rename(snapshot)
    finally:
        partial.unlink(missing_ok=True)
    return snapshot.name
