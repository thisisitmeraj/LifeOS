import os
from pathlib import Path

PROJECT_DATA_DIR = Path.home() / "LifeOS-Data"

DATA_DIR = Path(os.environ.get("LIFEOS_DATA_DIR", str(PROJECT_DATA_DIR))).expanduser().resolve()

DB_DIR = DATA_DIR / "db"
DATABASE_PATH = DB_DIR / "lifeos.db"
DATABASE_URL = f"sqlite:///{DATABASE_PATH.as_posix()}"


def ensure_data_directories() -> None:
    DB_DIR.mkdir(parents=True, exist_ok=True)
