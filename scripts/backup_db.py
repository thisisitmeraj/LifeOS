import sqlite3
from datetime import datetime

from app.config import DATA_DIR, DATABASE_PATH


def main() -> None:
    if not DATABASE_PATH.exists():
        print("No database exists yet. Backup skipped.")
        return

    backup_dir = DATA_DIR / "backups"
    backup_dir.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = backup_dir / f"lifeos_{timestamp}.db"

    try:
        with sqlite3.connect(DATABASE_PATH) as source:
            with sqlite3.connect(backup_path) as destination:
                source.backup(destination)
                result = destination.execute(
                    "PRAGMA integrity_check"
                ).fetchone()[0]

        if result != "ok":
            raise RuntimeError(f"Backup integrity check failed: {result}")

        print(f"Backup created: {backup_path}")
        print(f"Integrity check: {result}")

    except Exception:
        if backup_path.exists():
            backup_path.unlink()
        raise


if __name__ == "__main__":
    main()
