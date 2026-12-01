"""Bring the local database up to date before starting either server."""

from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from app.config import DATA_DIR, DATABASE_PATH, ensure_data_directories
from app.db.session import engine
from app.services.system import backup_database


def main() -> None:
    backend = Path(__file__).resolve().parents[1] / "backend"
    config = Config(str(backend / "alembic.ini"))
    config.set_main_option("script_location", str(backend / "migrations").replace("%", "%%"))
    head = ScriptDirectory.from_config(config).get_current_head()
    ensure_data_directories()
    if DATABASE_PATH.exists():
        with engine.connect() as connection:
            current = MigrationContext.configure(connection).get_current_revision()
        engine.dispose()
        if current == head:
            return
        backup_database(DATABASE_PATH, DATA_DIR)
    command.upgrade(config, "head")


if __name__ == "__main__":
    main()
